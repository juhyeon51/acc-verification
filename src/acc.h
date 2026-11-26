/*
 * acc.h - simplified Adaptive Cruise Control (requirements: requirements/requirements.yaml, req-v1.0)
 *
 * Pure step function (DC-01): the same prev and in always give the same output and next.
 * No globals, no dynamic memory (DC-02). One call = one control cycle (T = 0.05 s).
 *
 * If a struct layout changes, the ctypes binding (runner/acc_binding.py) must change too.
 */
#ifndef ACC_H
#define ACC_H

#include <stdbool.h>

typedef enum {
    ACC_OFF = 0,
    ACC_STANDBY = 1,
    ACC_ACTIVE_SPEED = 2,
    ACC_ACTIVE_FOLLOW = 3,
    ACC_FAULT = 4
} AccMode;

/* Field order follows definitions.inputs. */
typedef struct {
    double v_ego;          /* ego speed [m/s] */
    double v_set;          /* set speed [m/s] */
    bool lead_detected;    /* lead vehicle detected */
    bool range_valid;      /* range measurement valid (meaningful only if lead_detected) */
    double c;              /* clearance to lead vehicle [m] */
    double dv;             /* relative speed = lead - ego [m/s], negative when closing */
    bool driver_brake;     /* driver brake pedal */
    bool accel_override;   /* driver accelerator demand exceeds ACC demand */
    bool btn_on;           /* button events: true only in the cycle the button is pressed */
    bool btn_off;
    bool btn_set;
    bool btn_cancel;
    bool btn_gap;
    bool sensor_valid;     /* detection / ranging sensor healthy */
    bool engine_fault;
    bool brake_fault;
} AccInput;

/* Previous-cycle values needed by the requirements (DC-04). */
typedef struct {
    int mode;              /* AccMode; int for ctypes compatibility */
    double target_accel;   /* a_prev [m/s^2] */
    double time_gap;       /* prev.time_gap [s] */
    int notice_remaining;  /* cycles left for deactivation_notice, counting the current one (REQ-ACC-031) */
} AccState;

/* Field order follows definitions.outputs. */
typedef struct {
    int mode;              /* AccMode */
    double target_accel;   /* a_k [m/s^2] */
    double time_gap;       /* tau [s] */
    bool fault_indicator;
    bool deactivation_notice;
    bool vehicle_detected;
    bool takeover_request;
} AccOutput;

/* Fill s with definitions.initial_state (state before the first call). */
void acc_init(AccState *s);

/* Run one cycle. next may point to the same object as prev (prev is copied first). */
AccOutput acc_step(const AccState *prev, const AccInput *in, AccState *next);

#endif /* ACC_H */
