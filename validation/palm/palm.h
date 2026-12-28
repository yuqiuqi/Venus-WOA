#ifndef VENUS_PALM_H
#define VENUS_PALM_H
#include <stddef.h>
#include <stdint.h>

/* Stable detached FIFO payload after dummy removal. Synthetic prior state
 * bits 1 near, 2 pending change, 4 skip next IRQ record, 8 skip next work
 * record. Path 0 IRQ, 1 work. Require serialized complete observations.
 * Return -1 on invalid shape or unsupported dispatched event. Otherwise
 * low nibble = next state, bits 4..9 = transitions, bit 10 = stop seen,
 * bit 11 = at least one skip. No contact ID or rejection decision. */
int venus_palm_batch(unsigned state, unsigned path, const uint8_t *data, size_t bytes);
#endif
