#ifndef VENUS_DRAIN_H
#define VENUS_DRAIN_H
#include <stddef.h>
#include <stdint.h>

/* Detached hypotheses only, never a Windows estimate or charging decision.
 * Supply seven aligned readable words: query tag, current tag, power flags,
 * relative indicator, mWh, present rate bits, AtRate bits. Both rates are
 * signed 32-bit mW in two's complement. Supply an independently correlated
 * readable time-to-empty reply from known profile 1 (MiCode) or 2 (Linux).
 * -1 rejects. Bits 0 and 1 compare the observed seconds to floor projections
 * at the present and requested drains respectively. Zero request uses present. */
int venus_drain(unsigned profile, const uint32_t *v, size_t count,
                const uint8_t *reply, size_t size);
#endif
