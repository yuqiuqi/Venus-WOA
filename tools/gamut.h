#ifndef VENUS_GAMUT_H
#define VENUS_GAMUT_H
#include <stddef.h>
#include <stdint.h>

/* One readable DT property of eight big-endian WRGB coordinate cells.
 * Return -1 for null/wrong size, 1 for strict interior, 0 otherwise.
 * Geometry only. No unit conversion, panel identification or HDR decision. */
int venus_white_inside(const uint8_t *data, size_t bytes);
#endif
