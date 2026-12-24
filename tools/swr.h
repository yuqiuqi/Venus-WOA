#ifndef VENUS_SWR_H
#define VENUS_SWR_H
#include <stddef.h>
#include <stdint.h>

/* One synthetic join of five codec and three master big-endian cells.
 * Returns the TX selector array index for the pinned static profile,
 * or -1 on mismatch. Does not resolve the current selector value. */
int venus_tx_index(const uint8_t *data, size_t size);
#endif
