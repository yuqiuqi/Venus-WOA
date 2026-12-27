#ifndef VENUS_UCSI_DIFF_H
#define VENUS_UCSI_DIFF_H
#include <stddef.h>
#include <stdint.h>

/* Passive, stable, detached snapshots only. The 50-byte test envelope
 * assumes success (0) and a full payload (48). Return -1 for unsupported
 * shape, otherwise one mismatch bit per 48-byte window field, in order
 * from VERSION (bit 0) through MESSAGE OUT (bit 5). No protocol verdict. */
int venus_ucsi_diff(const uint8_t *before, size_t initial_size,
                    const uint8_t *reply, size_t reply_size,
                    const uint8_t *after, size_t final_size);
#endif
