#ifndef VENUS_GPI_H
#define VENUS_GPI_H
#include <stdint.h>
#include <stddef.h>

/* Offline exact match for two big-endian DT specifiers, TX then RX.
 * Caller resolves the provider and selects the expected serial engine
 * (1, 3, 6) and protocol (1 SPI or 3 I2C) from trusted metadata.
 * Returns 1 for matching bytes only. Never authorizes a transfer. */
int venus_gpi_pair(const uint8_t *data, size_t bytes, uint32_t provider,
                   uint32_t engine, uint32_t protocol);
#endif
