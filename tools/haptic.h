#ifndef VENUS_HAPTIC_H
#define VENUS_HAPTIC_H
#include <stddef.h>
#include <stdint.h>

/* Two consecutive 16-row inventories of (provider, effect ID, opaque label).
 * Caller interns complete property maps in a shared namespace. Never use
 * truncated hashes. Count in uint32_t elements. Invalid input returns -1.
 * Bits 0..5 compare PMIC IDs, 6..15 compare AW IDs. Offline data only. */
int venus_haptic_diff(const uint32_t *values, size_t count);
#endif
