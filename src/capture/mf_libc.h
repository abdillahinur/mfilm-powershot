/* The C library each side of the capture interface is built against. */
#ifndef MF_CAPTURE_LIBC_H
#define MF_CAPTURE_LIBC_H
/* arm_rules.inc defines VER_CHDK for the core, build_module.py the other. */
#if defined(CHDK_MODULE_CODE) || defined(VER_CHDK)
#define MF_CHDK 1
#include "stdlib.h"
#else
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef __clang__        /* CHDK has sprintf only; every use here is bounded */
#pragma clang diagnostic ignored "-Wdeprecated-declarations"
#endif
#endif
#endif
