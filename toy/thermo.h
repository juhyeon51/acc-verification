/*
 * thermo.h — 장난감 검증 대상: 상태가 있는 온도 조절기
 *
 * 목적: ACC 코드가 나오기 전에 러너(W2), 추적성(W1), 변이(W3) 도구를 개발·시험하기 위한 대상.
 * ACC와 같은 구조를 흉내 낸다.
 *   - 순수 함수 step 하나: Output thermo_step(const State *prev, const Input *in, State *next)
 *   - 전역 변수 없음, 동적 메모리 없음, 주기 실행(1주기 = 1 step 호출)
 *   - 열거형 출력(mode), 변화율 제한이 있는 실수 출력(power), 래치되는 고장(FAULT), 펄스 입력(버튼)
 *
 * 구조체 배치를 바꾸면 thermo.target.json도 함께 고쳐야 한다(C1 부록 대상 기술자).
 */
#ifndef THERMO_H
#define THERMO_H

#include <stdbool.h>
#include <stddef.h>

typedef enum {
    THERMO_OFF = 0,
    THERMO_IDLE = 1,
    THERMO_HEATING = 2,
    THERMO_FAULT = 3
} ThermoMode;

typedef struct {
    double temp;         /* 측정 온도 [°C] */
    double set_point;    /* 목표 온도 [°C] */
    bool sensor_valid;   /* 센서 유효 */
    bool btn_on;         /* ON 버튼 (펄스) */
    bool btn_off;        /* OFF 버튼 (펄스) */
} ThermoInput;

typedef struct {
    int mode;            /* ThermoMode. ctypes 호환을 위해 int로 고정 */
    double power;        /* 직전 주기의 히터 출력 [0, 1] */
    int invalid_count;   /* 연속 센서 무효 주기 수 */
} ThermoState;

typedef struct {
    int mode;            /* ThermoMode */
    double power;        /* 히터 출력 [0, 1] */
    bool fault;          /* 고장 표시 */
} ThermoOutput;

#define THERMO_HYST 0.5           /* 히스테리시스 [°C] */
#define THERMO_DP_MAX 0.1         /* 주기당 출력 변화 한계 */
#define THERMO_INVALID_LIMIT 3    /* 고장 판정 연속 무효 주기 수 */

void thermo_init(ThermoState *s);
ThermoOutput thermo_step(const ThermoState *prev, const ThermoInput *in, ThermoState *next);

/*
 * 대상 기술자 검증용 (C1 부록 A.3). 제품 기능이 아니다.
 * ACC에서는 이런 함수를 src/가 아니라 traceability/csrc/에 둔다. toy는 단순화를 위해 같은 파일에 둔다.
 *
 * sizeof: 구조체 전체 크기.
 * layout: 필드 i(0부터)의 이름, offset, 크기를 돌려준다. 반환값은 필드 개수이며,
 *         i가 범위 밖이면 출력 인자를 건드리지 않는다. 이름은 C 소스의 필드 이름 그대로(#f)다.
 */
size_t thermo_sizeof_input(void);
size_t thermo_sizeof_state(void);
size_t thermo_sizeof_output(void);
size_t thermo_layout_input(size_t i, const char **name, size_t *offset, size_t *size);
size_t thermo_layout_state(size_t i, const char **name, size_t *offset, size_t *size);
size_t thermo_layout_output(size_t i, const char **name, size_t *offset, size_t *size);

#endif
