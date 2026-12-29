#ifndef VENUS_BGRT_H
#define VENUS_BGRT_H
#include "extent.h"

/* Stable copied BGRT and BMP headers only, with exact readable lengths.
 * image describes the complete BMP numerically. Its address is never used
 * as a pointer. Return -1 outside the pinned system-logo metadata profile,
 * otherwise the extent.h intersection mask plus 16 if marked displayed.
 * No result establishes ownership, visible pixels or permission to map. */
int venus_bgrt(const uint8_t *table, size_t table_size, const uint8_t *bmp,
               size_t header_size, venus_span image);
#endif
