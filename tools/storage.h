/* Pure comparisons on copied numbers. No mapping or device operations. */
#ifndef VENUS_STORAGE_H
#define VENUS_STORAGE_H
#include <stdint.h>
#include <stddef.h>

/* Invalid interval returns -1, otherwise the result is the shared byte count. */
int64_t venus_overlap(uint32_t a, uint32_t n, uint32_t b, uint32_t m);
/* These return -1 outside the supported profile, else 0 or 1. */
int venus_mask_match(uint32_t stream, uint32_t mask, uint32_t output);
int venus_spi_match(uint32_t kind, uint32_t number, uint32_t flags, uint32_t gsi);
#endif
