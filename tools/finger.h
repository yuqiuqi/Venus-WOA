#ifndef VENUS_FINGER_H
#define VENUS_FINGER_H
#include <stddef.h>
#include <stdint.h>

/* Isolated synthetic FTS enter/motion sample, after transport framing.
 * Return -1 outside this subset. Otherwise pack kind (1 or 2), slot,
 * X and Y in descending 16-bit fields. No gesture or contact history. */
int64_t venus_finger(const uint8_t *data, size_t size);
#endif
