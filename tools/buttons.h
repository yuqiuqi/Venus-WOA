#ifndef VENUS_BUTTONS_H
#define VENUS_BUTTONS_H
#include <stddef.h>
#include <stdint.h>

/* Offline normalized ACPI0011 profile only. Caller checks UUID, package
 * boundaries, integer types and PM01 provider before flattening.
 * Four five-integer records, then three (pin, wake) pairs in resource order.
 * -1 rejects structure. Bits 0, 1, 2 identify a difference from the table
 * for power, volume up, volume down respectively. No physical inference. */
int venus_button_diff(const uint64_t *values, size_t count);
#endif
