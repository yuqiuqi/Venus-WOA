#ifndef VENUS_PRESS_H
#define VENUS_PRESS_H
#include <stddef.h>
#include <stdint.h>

struct venus_press {
    uint16_t x, y, area, overlap;
};

/* Same starting history, path and detached payload as venus_palm_batch.
 * Require known continuity and no outstanding skip on this path.
 * Exactly one complete long-press pair before stop. Raw words only.
 * Input stable and readable, output writable and disjoint.
 * Return 0 on success or -1 with output unchanged. No history update. */
int venus_press_decode(unsigned state, unsigned path, const uint8_t *data,
                       size_t bytes, struct venus_press *out);
#endif
