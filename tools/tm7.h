#ifndef VENUS_TM7_H
#define VENUS_TM7_H
#include <stddef.h>
#include <stdint.h>

/* Offline P06 only. Caller resolves providers and supplies eight direct
 * ADC TM7 child reg cells in tree order as host integers. Return the
 * zero-based declaration position or -1 on mismatch. Never a hardware
 * selector, physical location, temperature or permission to actuate. */
int venus_tm7_slot(const uint32_t *ids, size_t count, uint32_t sid, uint32_t channel);
#endif
