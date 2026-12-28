#ifndef VENUS_DFPS_H
#define VENUS_DFPS_H
#include <stddef.h>
#include <stdint.h>

/* Stable detached little-endian copy of exactly 324 bytes. Returns -1 for
 * null, wrong length or count above 16. Otherwise OR these diagnostics:
 * 1 no exact rate, 2 multiple exact rates, 4 any zero flag, 8 any flag > 1,
 * 16 first source candidate differs in rate, 32 first candidate has flag 0.
 * Only declared slots count. No code words, ownership or tuning validated.
 * The query is a VCO clock value, not a panel refresh frequency. */
int venus_dfps_diff(const uint8_t *copy, size_t length, uint64_t query);
#endif
