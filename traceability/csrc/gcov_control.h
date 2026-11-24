#ifndef GCOV_CONTROL_H
#define GCOV_CONTROL_H

/*
 * Per-test coverage control (traceability spike, decision 001).
 * Compiled only when ACC_GCOV_CONTROL is defined, i.e. in the
 * `make build-trace` coverage build (build-trace/); production builds never see these.
 */
#ifdef ACC_GCOV_CONTROL
/* Zero all in-memory gcov counters of this shared object. */
void cov_reset(void);
/* Write the current counters to .gcda (merges into an existing file). */
void cov_dump(void);
#endif

#endif /* GCOV_CONTROL_H */
