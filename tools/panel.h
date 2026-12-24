#ifndef VENUS_PANEL_H
#define VENUS_PANEL_H
#include <stddef.h>
#include <stdint.h>

/* Full-frame synthetic DSC estimate in whole microseconds or -1.
 * Nine host-order words: width, height, slice width, slice height,
 * slices per packet, compressed bpp, lane count, refresh Hz, clock Hz.
 * No hardware access. Success only means arithmetic consistency. */
int64_t venus_panel_us(const uint32_t *fields, size_t words);
#endif
