#ifndef VENUS_PCLK_H
#define VENUS_PCLK_H
#include <stddef.h>
#include <stdint.h>

/* Compare five host-order synthetic observations under the fixed K2
 * command-mode model. Profile (1 K2, 2 MP, 3 K2B), refresh Hz, transfer
 * microseconds, mode kHz and controller Hz. Return 1 for exact agreement
 * or -1 otherwise. No panel selection, frequency output or I/O. */
int venus_pclk(const uint32_t *row, size_t count);
#endif
