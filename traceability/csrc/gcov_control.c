#include "gcov_control.h"

#ifdef ACC_GCOV_CONTROL
/*
 * Provided by libgcov.a, which --coverage links statically into this .so.
 * They are not exported unless referenced, so ctypes cannot call them
 * directly; these thin wrappers pull them in and expose them.
 */
extern void __gcov_reset(void);
extern void __gcov_dump(void);

void cov_reset(void)
{
    __gcov_reset();
}

void cov_dump(void)
{
    __gcov_dump();
}
#endif /* ACC_GCOV_CONTROL */
