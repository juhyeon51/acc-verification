/*
 * acc.c - simplified ACC implementation (requirements: requirements/requirements.yaml, req-v1.0)
 *
 * Structure (decision 004, DC-03):
 *   - Each requirement's decision logic is a small static function with a tag comment
 *     directly above its definition (docs/interfaces.md C2).
 *   - Mode rules return the next coarse mode when they apply, TR_NONE otherwise, so the
 *     condition and the resulting mode live in the same tagged function.
 *   - Accel rules return true and write the value when they apply.
 *   - resolve_transition (REQ-ACC-016) and active_accel (REQ-ACC-022) carry the ordering.
 *   - apply_absolute_limits (REQ-ACC-023, 024) is the last stage of every output path.
 *   - acc_step only wires these together.
 *   - Helpers with no requirement decision (clamp, lin, in_range, min) have no tag.
 *   - A function that computes a defined term shared by several requirements is tagged with
 *     every requirement whose text uses that term directly (1:N, see the function comment).
 *
 * Timing (meta.timing): mode rules look at prev.mode; output rules look at the mode after
 * this cycle's transition; values computed this cycle (time_gap) are used this cycle.
 */
#include "acc.h"

#include <math.h>

/* ---- constants (definitions.*) ---- */
#define T_CYCLE 0.05          /* cycle_time [s] */
#define V_LOW 8.33            /* terms.v_low [m/s] */
#define V_OFF 5.56            /* terms.v_off [m/s] */
#define V_EGO_MIN 0.0         /* terms.v_ego_valid range */
#define V_EGO_MAX 70.0
#define V_SET_MIN 8.33        /* terms.v_set_in_range */
#define V_SET_MAX 41.67
#define C_RANGE_MIN 0.0       /* terms.plausible (2) */
#define C_RANGE_MAX 250.0
#define DV_RANGE_MIN (-70.0)
#define DV_RANGE_MAX 70.0
#define GAP_SHORT 1.0         /* terms.tau_set */
#define GAP_DEFAULT 1.5
#define GAP_LONG 2.0
#define C_MIN 5.0             /* terms.c_min [m] */
#define TTC_TH 2.5            /* terms.ttc_th [s] */
#define NOTICE_CYCLES 40      /* terms.notice_cycles */
#define K_V 0.4               /* control_law */
#define K_D 0.2
#define K_R 0.6
#define A_MAX_LO 4.0          /* limits.A_max = lin(v_ego, 4.0, 2.0), invalid v_ego: 2.0 */
#define A_MAX_HI 2.0
#define D_MAX_LO 5.0          /* limits.D_max = lin(v_ego, 5.0, 3.5), invalid v_ego: 5.0 */
#define D_MAX_HI 3.5
#define J_MAX_LO 5.0          /* limits.J_max = lin(v_ego, 5.0, 2.5), invalid v_ego: 2.5 */
#define J_MAX_HI 2.5

/* Coarse result of the mode transition; ACTIVE is refined by REQ-ACC-012. */
typedef enum { TR_NONE, TR_OFF, TR_STANDBY, TR_ACTIVE, TR_FAULT } Transition;

/* Which mode rule produced the transition (needed by system_exit, REQ-ACC-031, REQ-ACC-035). */
typedef enum {
    RULE_HOLD,
    RULE_OFF_BUTTON,       /* REQ-ACC-004 */
    RULE_STAY_OFF,         /* REQ-ACC-003 */
    RULE_FAULT,            /* REQ-ACC-013 */
    RULE_FAULT_HOLD,       /* REQ-ACC-015 */
    RULE_BRAKE,            /* REQ-ACC-007 */
    RULE_CANCEL,           /* REQ-ACC-008 */
    RULE_LOW_SPEED,        /* REQ-ACC-010 */
    RULE_SET_ACTIVATE,     /* REQ-ACC-005 */
    RULE_SET_IGNORED,      /* REQ-ACC-006 */
    RULE_POWER_ON_OK,      /* REQ-ACC-001 */
    RULE_POWER_ON_FAIL     /* REQ-ACC-002 */
} ModeRule;

typedef struct {
    Transition target;
    ModeRule rule;
} ModeDecision;

/* Inputs shared by the mode rules. */
typedef struct {
    AccMode prev_mode;
    const AccInput *in;
    bool plausible;
    double a_prev;
} RuleCtx;

/* ---- generic helpers (no requirement decision) ---- */

/* Closed range check written so that NaN is out of range (DC-05). */
static bool in_range(double x, double lo, double hi)
{
    return x >= lo && x <= hi;
}

static double min_d(double a, double b)
{
    return (a < b) ? a : b;
}

static double max_d(double a, double b)
{
    return (a > b) ? a : b;
}

static double clamp_d(double x, double lo, double hi)
{
    if (x < lo) {
        return lo;
    }
    if (x > hi) {
        return hi;
    }
    return x;
}

/* limits.lin: y5 for v <= 5, y20 for v >= 20, linear in between. */
static double lin(double v, double y5, double y20)
{
    if (v <= 5.0) {
        return y5;
    }
    if (v >= 20.0) {
        return y20;
    }
    return y5 + (y20 - y5) * (v - 5.0) / 15.0;
}

static bool is_active(AccMode m)
{
    return m == ACC_ACTIVE_SPEED || m == ACC_ACTIVE_FOLLOW;
}

/* A stored mode outside the enum (corrupted state) is treated as FAULT, the safe state.
 * This is a defensive design choice, not a requirement. */
static AccMode sanitize_mode(int raw)
{
    switch (raw) {
    case ACC_OFF:
    case ACC_STANDBY:
    case ACC_ACTIVE_SPEED:
    case ACC_ACTIVE_FOLLOW:
    case ACC_FAULT:
        return (AccMode)raw;
    default:
        return ACC_FAULT;
    }
}

/* ---- input plausibility ---- */

/* @implements REQ-ACC-014 */
static bool check_plausibility(AccMode prev_mode, const AccInput *in)
{
    if (!in_range(in->v_ego, V_EGO_MIN, V_EGO_MAX)) {
        return false;
    }
    if (in->lead_detected && in->range_valid) {
        if (!(in_range(in->c, C_RANGE_MIN, C_RANGE_MAX) && in_range(in->dv, DV_RANGE_MIN, DV_RANGE_MAX))) {
            return false;
        }
    }
    if (is_active(prev_mode) && !in_range(in->v_set, V_SET_MIN, V_SET_MAX)) {
        return false;
    }
    if (prev_mode == ACC_STANDBY && in->btn_set && isnan(in->v_set)) {
        return false;
    }
    return true;
}

/* ---- mode rules (guards use prev.mode) ---- */

/* @implements REQ-ACC-004 */
static Transition rule_off_button(const RuleCtx *c)
{
    if (c->prev_mode != ACC_OFF && c->in->btn_off) {
        return TR_OFF;
    }
    return TR_NONE;
}

/* @implements REQ-ACC-003 */
static Transition rule_stay_off(const RuleCtx *c)
{
    if (c->prev_mode == ACC_OFF && (!c->in->btn_on || c->in->btn_off)) {
        return TR_OFF;
    }
    return TR_NONE;
}

/* fault_condition = not sensor_valid or engine_fault or brake_fault or not plausible.
 * @implements REQ-ACC-013 */
static Transition rule_fault(const RuleCtx *c)
{
    bool fault_condition = !c->in->sensor_valid || c->in->engine_fault || c->in->brake_fault || !c->plausible;

    if ((c->prev_mode == ACC_STANDBY || is_active(c->prev_mode)) && fault_condition) {
        return TR_FAULT;
    }
    return TR_NONE;
}

/* @implements REQ-ACC-015 */
static Transition rule_fault_hold(const RuleCtx *c)
{
    if (c->prev_mode == ACC_FAULT && !c->in->btn_off) {
        return TR_FAULT;
    }
    return TR_NONE;
}

/* @implements REQ-ACC-007 */
static Transition rule_brake(const RuleCtx *c)
{
    if (is_active(c->prev_mode) && c->in->driver_brake) {
        return TR_STANDBY;
    }
    return TR_NONE;
}

/* @implements REQ-ACC-008 */
static Transition rule_cancel(const RuleCtx *c)
{
    if (is_active(c->prev_mode) && c->in->btn_cancel) {
        return TR_STANDBY;
    }
    return TR_NONE;
}

/* @implements REQ-ACC-010 */
static Transition rule_low_speed(const RuleCtx *c)
{
    if (is_active(c->prev_mode) && c->in->v_ego < V_OFF) {
        return TR_STANDBY;
    }
    return TR_NONE;
}

/* @implements REQ-ACC-005 */
static Transition rule_set_activate(const RuleCtx *c)
{
    const AccInput *in = c->in;

    if (c->prev_mode == ACC_STANDBY && in->btn_set && !in->driver_brake && !in->btn_cancel
        && in->v_ego > V_LOW && in_range(in->v_set, V_SET_MIN, V_SET_MAX) && c->a_prev >= 0.0) {
        return TR_ACTIVE;
    }
    return TR_NONE;
}

/* @implements REQ-ACC-006 */
static Transition rule_set_ignored(const RuleCtx *c)
{
    const AccInput *in = c->in;

    if (c->prev_mode == ACC_STANDBY && in->btn_set
        && (in->v_ego <= V_LOW || in->driver_brake || in->btn_cancel
            || !in_range(in->v_set, V_SET_MIN, V_SET_MAX) || c->a_prev < 0.0)) {
        return TR_STANDBY;
    }
    return TR_NONE;
}

/* self_test_ok = sensor_valid and not engine_fault and not brake_fault and plausible.
 * @implements REQ-ACC-001 */
static Transition rule_power_on_ok(const RuleCtx *c)
{
    const AccInput *in = c->in;
    bool self_test_ok = in->sensor_valid && !in->engine_fault && !in->brake_fault && c->plausible;

    if (c->prev_mode == ACC_OFF && in->btn_on && !in->btn_off && self_test_ok) {
        return TR_STANDBY;
    }
    return TR_NONE;
}

/* @implements REQ-ACC-002 */
static Transition rule_power_on_fail(const RuleCtx *c)
{
    const AccInput *in = c->in;
    bool self_test_ok = in->sensor_valid && !in->engine_fault && !in->brake_fault && c->plausible;

    if (c->prev_mode == ACC_OFF && in->btn_on && !in->btn_off && !self_test_ok) {
        return TR_FAULT;
    }
    return TR_NONE;
}

static Transition hold_transition(AccMode prev_mode)
{
    switch (prev_mode) {
    case ACC_OFF:
        return TR_OFF;
    case ACC_STANDBY:
        return TR_STANDBY;
    case ACC_ACTIVE_SPEED:
    case ACC_ACTIVE_FOLLOW:
        return TR_ACTIVE;
    case ACC_FAULT:
    default:
        return TR_FAULT;
    }
}

static bool try_rule(Transition t, ModeRule rule, ModeDecision *d)
{
    if (t == TR_NONE) {
        return false;
    }
    d->target = t;
    d->rule = rule;
    return true;
}

/*
 * Priority (definitions.priority): OFF button > fault condition > driver brake > CANCEL
 * > low-speed exit > SET > ON. The first rule that applies wins; if none applies the
 * previous mode is held (ACTIVE stays ACTIVE, sub-mode by REQ-ACC-012).
 * @implements REQ-ACC-016
 */
static ModeDecision resolve_transition(const RuleCtx *c)
{
    ModeDecision d;

    if (try_rule(rule_off_button(c), RULE_OFF_BUTTON, &d)
        || try_rule(rule_stay_off(c), RULE_STAY_OFF, &d)
        || try_rule(rule_fault(c), RULE_FAULT, &d)
        || try_rule(rule_fault_hold(c), RULE_FAULT_HOLD, &d)
        || try_rule(rule_brake(c), RULE_BRAKE, &d)
        || try_rule(rule_cancel(c), RULE_CANCEL, &d)
        || try_rule(rule_low_speed(c), RULE_LOW_SPEED, &d)
        || try_rule(rule_set_activate(c), RULE_SET_ACTIVATE, &d)
        || try_rule(rule_set_ignored(c), RULE_SET_IGNORED, &d)
        || try_rule(rule_power_on_ok(c), RULE_POWER_ON_OK, &d)
        || try_rule(rule_power_on_fail(c), RULE_POWER_ON_FAIL, &d)) {
        return d;
    }
    d.target = hold_transition(c->prev_mode);
    d.rule = RULE_HOLD;
    return d;
}

/* ---- time gap ---- */

/* gap_next: 1.5 -> 2.0, 2.0 -> 1.0, 1.0 -> 1.5. Classified by midpoints (no == on doubles).
 * @implements REQ-ACC-017 */
static double update_time_gap(AccMode prev_mode, bool btn_gap, double prev_gap)
{
    if ((prev_mode == ACC_STANDBY || is_active(prev_mode)) && btn_gap) {
        if (prev_gap < (GAP_SHORT + GAP_DEFAULT) / 2.0) {
            return GAP_DEFAULT;
        }
        if (prev_gap < (GAP_DEFAULT + GAP_LONG) / 2.0) {
            return GAP_LONG;
        }
        return GAP_SHORT;
    }
    return prev_gap;
}

/* @implements REQ-ACC-035 */
static double reset_gap_on_power_on(ModeRule rule, double gap)
{
    if (rule == RULE_POWER_ON_OK) {
        return GAP_DEFAULT;
    }
    return gap;
}

/* ---- control law ---- */

/* Term imminent; used directly by the texts of REQ-ACC-012, 022, 033, 034 (1:N).
 * @implements REQ-ACC-012, REQ-ACC-022, REQ-ACC-033, REQ-ACC-034 */
static bool is_imminent(const AccInput *in)
{
    if (in->lead_detected && in->range_valid && in->dv < 0.0) {
        return in->c / (-in->dv) < TTC_TH;
    }
    return false;
}

/* @implements REQ-ACC-018 */
static double speed_control_accel(double v_set, double v_ego)
{
    return K_V * (v_set - v_ego);
}

/* d_des uses this cycle's time_gap (meta.timing (4)).
 * @implements REQ-ACC-019 */
static double gap_control_accel(const AccInput *in, double time_gap)
{
    double d_des;

    if (!in->lead_detected) {
        return INFINITY;
    }
    if (!in->range_valid) {
        return 0.0;
    }
    d_des = max_d(C_MIN, time_gap * in->v_ego);
    return K_D * (in->c - d_des) + K_R * in->dv;
}

/* @implements REQ-ACC-012 */
static AccMode select_active_submode(bool imminent, double a_speed, double a_gap)
{
    if (imminent) {
        return ACC_ACTIVE_FOLLOW;
    }
    if (a_gap < a_speed) {
        return ACC_ACTIVE_FOLLOW;
    }
    return ACC_ACTIVE_SPEED;
}

/* @implements REQ-ACC-021 */
static double select_lower_accel(double a_speed, double a_gap)
{
    return min_d(a_speed, a_gap);
}

/* ---- limits ---- */

/* da_max = J_max * T; used directly by the texts of REQ-ACC-022, 025, 027, 034 (1:N).
 * @implements REQ-ACC-022, REQ-ACC-025, REQ-ACC-027, REQ-ACC-034 */
static double accel_step_limit(double v_ego)
{
    double j_max = in_range(v_ego, V_EGO_MIN, V_EGO_MAX) ? lin(v_ego, J_MAX_LO, J_MAX_HI) : J_MAX_HI;

    return j_max * T_CYCLE;
}

/* Last stage of every output path (output_pipeline). Invalid v_ego uses the conservative
 * constants: lowest A_max, largest D_max.
 * @implements REQ-ACC-023, REQ-ACC-024 */
static double apply_absolute_limits(double a, double v_ego)
{
    bool v_valid = in_range(v_ego, V_EGO_MIN, V_EGO_MAX);
    double a_max = v_valid ? lin(v_ego, A_MAX_LO, A_MAX_HI) : A_MAX_HI;
    double d_max = v_valid ? lin(v_ego, D_MAX_LO, D_MAX_HI) : D_MAX_LO;

    return clamp_d(a, -d_max, a_max);
}

/* ---- ACTIVE output ---- */

/* @implements REQ-ACC-009 */
static bool override_rule(const AccInput *in, double *a)
{
    if (in->accel_override) {
        *a = 0.0;
        return true;
    }
    return false;
}

/* @implements REQ-ACC-034 */
static bool imminent_decel_rule(bool imminent, double a_prev, double da_max, double *a)
{
    if (imminent) {
        *a = min_d(a_prev, 0.0) - da_max;
        return true;
    }
    return false;
}

/* @implements REQ-ACC-011 */
static bool inhibit_low_speed(double v_ego)
{
    return v_ego <= V_LOW;
}

/* @implements REQ-ACC-020 */
static bool inhibit_range_unknown(const AccInput *in)
{
    return in->lead_detected && !in->range_valid;
}

/* a_ref = min(a_prev, 0) under accel_inhibit, else a_prev; clamp to a_ref +- da_max.
 * @implements REQ-ACC-025 */
static double apply_rate_limit(double a_lim, double a_prev, bool inhibit, double da_max)
{
    double a_ref = inhibit ? min_d(a_prev, 0.0) : a_prev;

    return clamp_d(a_lim, a_ref - da_max, a_ref + da_max);
}

/*
 * ACTIVE path: override (009) > imminent (034) > base calculation (021) -> accel inhibit
 * (011, 020) -> rate limit (025). The absolute limits are applied afterwards by the caller.
 * @implements REQ-ACC-022
 */
static double active_accel(const AccInput *in, double a_prev, bool imminent,
                           double a_speed, double a_gap, double da_max)
{
    double a;
    double a_cmd;
    double a_lim;
    bool inhibit;

    if (override_rule(in, &a)) {
        return a;
    }
    if (imminent_decel_rule(imminent, a_prev, da_max, &a)) {
        return a;
    }
    a_cmd = select_lower_accel(a_speed, a_gap);
    inhibit = inhibit_low_speed(in->v_ego) || inhibit_range_unknown(in);
    a_lim = inhibit ? min_d(a_cmd, 0.0) : a_cmd;
    return apply_rate_limit(a_lim, a_prev, inhibit, da_max);
}

/* ---- STANDBY / FAULT / OFF output ---- */

/* Term releasing (with system_exit); used directly by the texts of REQ-ACC-026, 027, 028 (1:N).
 * system_exit: this cycle REQ-ACC-010 or REQ-ACC-013 moved the mode out of ACTIVE.
 * @implements REQ-ACC-026, REQ-ACC-027, REQ-ACC-028 */
static bool is_releasing(AccMode mode, AccMode prev_mode, ModeRule rule, double a_prev)
{
    bool inactive_now = (mode == ACC_STANDBY || mode == ACC_FAULT);
    bool system_exit = is_active(prev_mode) && (rule == RULE_LOW_SPEED || rule == RULE_FAULT);
    bool still_releasing = (prev_mode == ACC_STANDBY || prev_mode == ACC_FAULT) && a_prev < 0.0;

    return inactive_now && (system_exit || still_releasing);
}

/* @implements REQ-ACC-029 */
static bool brake_fault_stop_rule(AccMode mode, const AccInput *in, double *a)
{
    if (mode == ACC_FAULT && in->brake_fault) {
        *a = 0.0;
        return true;
    }
    return false;
}

/* @implements REQ-ACC-028 */
static bool driver_intervention_rule(bool releasing, const AccInput *in, double *a)
{
    if (releasing && (in->driver_brake || in->accel_override || in->btn_cancel)) {
        *a = 0.0;
        return true;
    }
    return false;
}

/* @implements REQ-ACC-027 */
static bool release_ramp_rule(bool releasing, double a_prev, double da_max, double *a)
{
    if (releasing) {
        *a = (a_prev > 0.0) ? 0.0 : min_d(0.0, a_prev + da_max);
        return true;
    }
    return false;
}

/* Reached only when no rule above applied, i.e. not releasing.
 * @implements REQ-ACC-026 */
static double inactive_rest_accel(void)
{
    return 0.0;
}

/*
 * STANDBY / FAULT / OFF path: brake fault stop (029) and driver intervention (028) first,
 * then gradual release (027), otherwise rest at 0.0 (026). The absolute limits are applied
 * afterwards by the caller.
 * @implements REQ-ACC-026, REQ-ACC-027
 */
static double inactive_accel(AccMode mode, bool releasing, const AccInput *in,
                             double a_prev, double da_max)
{
    double a;

    if (brake_fault_stop_rule(mode, in, &a)) {
        return a;
    }
    if (driver_intervention_rule(releasing, in, &a)) {
        return a;
    }
    if (release_ramp_rule(releasing, a_prev, da_max, &a)) {
        return a;
    }
    return inactive_rest_accel();
}

/* ---- driver information ---- */

/* @implements REQ-ACC-030 */
static bool fault_indicator_of(AccMode mode)
{
    return mode == ACC_FAULT;
}

/* @implements REQ-ACC-032 */
static bool vehicle_detected_of(AccMode mode)
{
    return mode == ACC_ACTIVE_FOLLOW;
}

/* @implements REQ-ACC-033 */
static bool takeover_request_of(AccMode mode, bool imminent)
{
    return is_active(mode) && imminent;
}

/* Remaining notice cycles including this one: entry cycle sets NOTICE_CYCLES,
 * OFF or ACTIVE clears it, otherwise it counts down (FAULT keeps counting).
 * @implements REQ-ACC-031 */
static int update_notice(ModeRule rule, AccMode mode, int prev_remaining)
{
    if (rule == RULE_LOW_SPEED) {
        return NOTICE_CYCLES;
    }
    if (mode == ACC_OFF || is_active(mode)) {
        return 0;
    }
    if (prev_remaining > 0) {
        return prev_remaining - 1;
    }
    return 0;
}

/* ---- public API ---- */

void acc_init(AccState *s)
{
    s->mode = ACC_OFF;
    s->target_accel = 0.0;
    s->time_gap = GAP_DEFAULT;
    s->notice_remaining = 0;
}

static AccMode mode_of(Transition t)
{
    switch (t) {
    case TR_OFF:
        return ACC_OFF;
    case TR_STANDBY:
        return ACC_STANDBY;
    case TR_ACTIVE:
        return ACC_ACTIVE_SPEED; /* placeholder; refined by select_active_submode */
    case TR_FAULT:
    case TR_NONE:
    default:
        return ACC_FAULT;
    }
}

AccOutput acc_step(const AccState *prev, const AccInput *in, AccState *next)
{
    AccState p = *prev; /* copy first so next may alias prev */
    AccMode prev_mode = sanitize_mode(p.mode);
    RuleCtx ctx;
    ModeDecision d;
    AccMode mode;
    AccOutput out;
    double time_gap;
    double da_max;
    double a;
    bool imminent;

    ctx.prev_mode = prev_mode;
    ctx.in = in;
    ctx.plausible = check_plausibility(prev_mode, in);
    ctx.a_prev = p.target_accel;
    d = resolve_transition(&ctx);

    time_gap = reset_gap_on_power_on(d.rule, update_time_gap(prev_mode, in->btn_gap, p.time_gap));
    imminent = is_imminent(in);
    da_max = accel_step_limit(in->v_ego);

    if (d.target == TR_ACTIVE) {
        double a_speed = speed_control_accel(in->v_set, in->v_ego);
        double a_gap = gap_control_accel(in, time_gap);

        mode = select_active_submode(imminent, a_speed, a_gap);
        a = active_accel(in, p.target_accel, imminent, a_speed, a_gap, da_max);
    } else {
        bool releasing;

        mode = mode_of(d.target);
        releasing = is_releasing(mode, prev_mode, d.rule, p.target_accel);
        a = inactive_accel(mode, releasing, in, p.target_accel, da_max);
    }
    a = apply_absolute_limits(a, in->v_ego);

    out.mode = (int)mode;
    out.target_accel = a;
    out.time_gap = time_gap;
    out.fault_indicator = fault_indicator_of(mode);
    out.vehicle_detected = vehicle_detected_of(mode);
    out.takeover_request = takeover_request_of(mode, imminent);

    next->mode = (int)mode;
    next->target_accel = a;
    next->time_gap = time_gap;
    next->notice_remaining = update_notice(d.rule, mode, p.notice_remaining);
    out.deactivation_notice = next->notice_remaining > 0;
    return out;
}
