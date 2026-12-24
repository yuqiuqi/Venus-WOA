#ifndef VENUS_UFS_CLOCK_H
#define VENUS_UFS_CLOCK_H
#include <stdint.h>
#include <stddef.h>
/* Compare a readable, normalized byte span with the fixed host profile.
 * Each record has four big-endian words: provider tag, index, min, max.
 * No raw phandles, hardware handles or real clock operations. */
int venus_ufs_clocks(const uint8_t *bytes, size_t size);
#endif
