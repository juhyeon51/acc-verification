/*
 * acc_layout.c - struct layout tables for the ACC target descriptor
 * (runner/targets/acc.target.json, docs/interfaces.md C1 appendix A.3).
 *
 * Measurement-tool code, not product code: lives outside src/ and is linked only
 * into the runner build (build-runner/), never into build/.
 *
 * Review item: when a field is added to AccInput/AccState/AccOutput in src/acc.h,
 * add it to the table here too. A field missing from both this table and the
 * descriptor cannot be detected (A.3 known limitation).
 */
#include <stddef.h>

#include "../../src/acc.h"

typedef struct {
    const char *name;
    size_t offset;
    size_t size;
} FieldInfo;

#define FIELD(T, f) { #f, offsetof(T, f), sizeof(((T *)0)->f) }
#define N_FIELDS(a) (sizeof(a) / sizeof((a)[0]))

static const FieldInfo INPUT_FIELDS[] = {
    FIELD(AccInput, v_ego), FIELD(AccInput, v_set), FIELD(AccInput, lead_detected),
    FIELD(AccInput, range_valid), FIELD(AccInput, c), FIELD(AccInput, dv),
    FIELD(AccInput, driver_brake), FIELD(AccInput, accel_override), FIELD(AccInput, btn_on),
    FIELD(AccInput, btn_off), FIELD(AccInput, btn_set), FIELD(AccInput, btn_cancel),
    FIELD(AccInput, btn_gap), FIELD(AccInput, sensor_valid), FIELD(AccInput, engine_fault),
    FIELD(AccInput, brake_fault),
};
static const FieldInfo STATE_FIELDS[] = {
    FIELD(AccState, mode), FIELD(AccState, target_accel), FIELD(AccState, time_gap),
    FIELD(AccState, notice_remaining),
};
static const FieldInfo OUTPUT_FIELDS[] = {
    FIELD(AccOutput, mode), FIELD(AccOutput, target_accel), FIELD(AccOutput, time_gap),
    FIELD(AccOutput, fault_indicator), FIELD(AccOutput, deactivation_notice),
    FIELD(AccOutput, vehicle_detected), FIELD(AccOutput, takeover_request),
};

size_t acc_sizeof_input(void);
size_t acc_sizeof_state(void);
size_t acc_sizeof_output(void);
size_t acc_layout_input(size_t i, const char **name, size_t *offset, size_t *size);
size_t acc_layout_state(size_t i, const char **name, size_t *offset, size_t *size);
size_t acc_layout_output(size_t i, const char **name, size_t *offset, size_t *size);

/* Writes field i (if in range) and returns the field count. */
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

size_t acc_sizeof_input(void) { return sizeof(AccInput); }
size_t acc_sizeof_state(void) { return sizeof(AccState); }
size_t acc_sizeof_output(void) { return sizeof(AccOutput); }

size_t acc_layout_input(size_t i, const char **name, size_t *offset, size_t *size)
{
    return layout(INPUT_FIELDS, N_FIELDS(INPUT_FIELDS), i, name, offset, size);
}

size_t acc_layout_state(size_t i, const char **name, size_t *offset, size_t *size)
{
    return layout(STATE_FIELDS, N_FIELDS(STATE_FIELDS), i, name, offset, size);
}

size_t acc_layout_output(size_t i, const char **name, size_t *offset, size_t *size)
{
    return layout(OUTPUT_FIELDS, N_FIELDS(OUTPUT_FIELDS), i, name, offset, size);
}
