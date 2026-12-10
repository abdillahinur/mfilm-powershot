/* Exact-width types matching CHDK r5560 flt.h on ARMv5TE. GPL-2.0-or-later. */
#ifndef MF_CHDK_STDINT_H
#define MF_CHDK_STDINT_H
typedef signed char int8_t;
typedef unsigned char uint8_t;
typedef short int16_t;
typedef unsigned short uint16_t;
typedef int int32_t;
typedef unsigned int uint32_t;
typedef long long int64_t;
typedef unsigned long long uint64_t;
typedef long long intmax_t;
typedef unsigned long long uintmax_t;
typedef int intptr_t;
typedef unsigned int uintptr_t;
#define INT32_MAX 2147483647
#define UINT32_MAX 4294967295u
#endif
