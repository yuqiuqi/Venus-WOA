#ifndef VENUS_EXTENT_H
#define VENUS_EXTENT_H
#include "../../tools/layout.h"
#include "../coverage/coverage.h"

/* Detached, stable GOP fields and a numeric query only. Exact Silicium
 * SimpleFb Venus profile. Return -1 for invalid range or mismatched mode.
 * Otherwise OR every intersected class: frame 1, rest of splash 2,
 * refresh data 4, outside the combined reservation 8. No access rights. */
int venus_display_extent(const struct mode *mode, uint64_t base, venus_span query);
#endif
