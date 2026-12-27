#ifndef VENUS_RATIO_H
#define VENUS_RATIO_H
#include <stddef.h>
#include <stdint.h>

/* Offline comparison only. Five aligned words: query tag, current tag,
 * relative indicator (1), relative design and relative full. Supply two
 * adjacent 24-byte detached scalar replies in design then full order.
 * Require independently verified profile, correlation, one battery and
 * epoch, and common charge units for the two raw values. Stable readable
 * spans only. No inference of energy, health, profile or actual units.
 * Return -1 on rejection. Otherwise bits 1, 2 and 4 indicate agreement
 * with exact, floor and nearest (ties up) scaling respectively. */
int venus_ratio(unsigned profile, const uint32_t *v, size_t count,
                const uint8_t *frames, size_t bytes);
#endif
