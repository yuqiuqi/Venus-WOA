#ifndef VENUS_GICC_EXTENT_H
#define VENUS_GICC_EXTENT_H
#include <stddef.h>
#include <stdint.h>

/* Supply exactly eight contiguous detached GICC records, no MADT
 * header or following records. Require one UID each from 0 through 7.
 * -1 invalid shape, -2 field absent, 0..65535 raw value only.
 * Never interpret a returned number as an authorized interrupt. */
int venus_gicc_trbe(const uint8_t *records, size_t count, uint32_t uid);
#endif
