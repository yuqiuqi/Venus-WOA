#ifndef VENUS_SBC_H
#define VENUS_SBC_H
#include <stddef.h>
#include <stdint.h>

/* Exactly four readable A2DP SBC configuration bytes and one detached
 * observed bitpool. Return expected frame size in bytes or -1 on mismatch.
 * No frame data or capability lists. Only the observed pool is evaluated
 * for mode and bitrate limits. */
int venus_sbc(const uint8_t *p, size_t n, unsigned pool);
#endif
