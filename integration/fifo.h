#ifndef VENUS_FIFO_H
#define VENUS_FIFO_H
#include <stddef.h>
#include <stdint.h>

/* Detached synthetic receive data including the leading dummy byte.
 * Local status 1 means complete, 0 means absent (NULL, 0, 0).
 * Any other status invalidates the entire observation. */
struct venus_read {
    const uint8_t *data;
    size_t size;
    int status;
};

/* Require stable readable spans and a disjoint writable output of exactly
 * the payload length. Returns bytes (8..256) or -1 with no output change.
 * No event filtering, continuity check or frame boundary inference. */
int venus_fifo(struct venus_read head, struct venus_read tail,
               uint8_t *out, size_t length);
#endif
