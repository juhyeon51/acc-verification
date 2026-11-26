/*
 * thermo.c — 장난감 온도 조절기 구현 (요구사항: toy/requirements.yaml)
 *
 * 요구사항 태그(implements) 문법은 docs/interfaces.md C2를 따른다.
 * 태그가 없는 함수(thermo_step, thermo_init 등)는 요구사항에 직접 대응하지 않는 조립·기반 코드다.
 */
#include "thermo.h"

/* @implements REQ-TOY-006 */
static int update_invalid_count(int prev_count, bool sensor_valid)
{
    if (sensor_valid) {
        return 0;
    }
    if (prev_count >= THERMO_INVALID_LIMIT) {
        return THERMO_INVALID_LIMIT; /* 포화: 오버플로 방지 */
    }
    return prev_count + 1;
}

/*
 * 모드 전이. 우선순위: OFF 버튼(002) > 센서 고장(006) > 나머지.
 * @implements REQ-TOY-001, REQ-TOY-002, REQ-TOY-003
 * @implements REQ-TOY-004, REQ-TOY-006, REQ-TOY-007
 */
static ThermoMode next_mode(ThermoMode mode, const ThermoInput *in, int invalid_count)
{
    if (in->btn_off) {
        return THERMO_OFF;
    }
    switch (mode) {
    case THERMO_OFF:
        return in->btn_on ? THERMO_IDLE : THERMO_OFF;
    case THERMO_IDLE:
    case THERMO_HEATING:
        if (invalid_count >= THERMO_INVALID_LIMIT) {
            return THERMO_FAULT;
        }
        if (!in->sensor_valid) {
            return mode; /* 무효 측정값으로는 전이하지 않는다 */
        }
        if (mode == THERMO_IDLE && in->temp < in->set_point - THERMO_HYST) {
            return THERMO_HEATING;
        }
        if (mode == THERMO_HEATING && in->temp > in->set_point + THERMO_HYST) {
            return THERMO_IDLE;
        }
        return mode;
    case THERMO_FAULT:
    default:
        return THERMO_FAULT; /* 알 수 없는 값도 안전 상태로 */
    }
}

/* @implements REQ-TOY-005 */
static double rate_limit(double prev, double target, double step_max)
{
    if (target > prev + step_max) {
        return prev + step_max;
    }
    if (target < prev - step_max) {
        return prev - step_max;
    }
    return target;
}

/* @implements REQ-TOY-005 */
static double next_power(ThermoMode mode, double prev_power)
{
    switch (mode) {
    case THERMO_HEATING:
        return rate_limit(prev_power, 1.0, THERMO_DP_MAX);
    case THERMO_IDLE:
        return rate_limit(prev_power, 0.0, THERMO_DP_MAX);
    case THERMO_OFF:
    case THERMO_FAULT:
    default:
        return 0.0; /* 즉시 차단 */
    }
}

void thermo_init(ThermoState *s)
{
    s->mode = THERMO_OFF;
    s->power = 0.0;
    s->invalid_count = 0;
}

ThermoOutput thermo_step(const ThermoState *prev, const ThermoInput *in, ThermoState *next)
{
    ThermoOutput out;
    ThermoMode mode;
    int count;

    count = update_invalid_count(prev->invalid_count, in->sensor_valid);
    mode = next_mode((ThermoMode)prev->mode, in, count);
    if (mode == THERMO_OFF) {
        count = 0;
    }

    next->mode = (int)mode;
    next->power = next_power(mode, prev->power);
    next->invalid_count = count;

    out.mode = next->mode;
    out.power = next->power;
    out.fault = (mode == THERMO_FAULT);
    return out;
}

/* ---- 대상 기술자 검증용 (docs/interfaces.md A.3). 요구사항과 무관 ---- */

typedef struct {
    const char *name;
    size_t offset;
    size_t size;
} FieldInfo;

#define FIELD(T, f) { #f, offsetof(T, f), sizeof(((T *)0)->f) }
#define N_FIELDS(a) (sizeof(a) / sizeof((a)[0]))

static const FieldInfo INPUT_FIELDS[] = {
    FIELD(ThermoInput, temp), FIELD(ThermoInput, set_point), FIELD(ThermoInput, sensor_valid),
    FIELD(ThermoInput, btn_on), FIELD(ThermoInput, btn_off),
};
static const FieldInfo STATE_FIELDS[] = {
    FIELD(ThermoState, mode), FIELD(ThermoState, power), FIELD(ThermoState, invalid_count),
};
static const FieldInfo OUTPUT_FIELDS[] = {
    FIELD(ThermoOutput, mode), FIELD(ThermoOutput, power), FIELD(ThermoOutput, fault),
};

static size_t layout(const FieldInfo *t, size_t n, size_t i,
                     const char **name, size_t *offset, size_t *size)
{
    if (i < n) {
        *name = t[i].name;
        *offset = t[i].offset;
        *size = t[i].size;
    }
    return n;
}

size_t thermo_sizeof_input(void) { return sizeof(ThermoInput); }
size_t thermo_sizeof_state(void) { return sizeof(ThermoState); }
size_t thermo_sizeof_output(void) { return sizeof(ThermoOutput); }

size_t thermo_layout_input(size_t i, const char **name, size_t *offset, size_t *size)
{
    return layout(INPUT_FIELDS, N_FIELDS(INPUT_FIELDS), i, name, offset, size);
}
size_t thermo_layout_state(size_t i, const char **name, size_t *offset, size_t *size)
{
    return layout(STATE_FIELDS, N_FIELDS(STATE_FIELDS), i, name, offset, size);
}
size_t thermo_layout_output(size_t i, const char **name, size_t *offset, size_t *size)
{
    return layout(OUTPUT_FIELDS, N_FIELDS(OUTPUT_FIELDS), i, name, offset, size);
}
