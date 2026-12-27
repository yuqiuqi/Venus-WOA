#ifndef VENUS_WAKE_H
#define VENUS_WAKE_H
#include <stddef.h>
#include <stdint.h>

/* Passive number comparison. Supply stable readable arrays of aligned
 * (TLMM line, PDC input) pairs and (input, SPI, count) ranges from the
 * same verified domain. Snapshot limits and MiCode exclusions only.
 * -1 invalid, -2 absent, -3 reserved, otherwise a numerical coincidence.
 * Never use this result for ACPI pin translation or interrupt assignment. */
int venus_wake_line(uint32_t gsi, const uint32_t (*pairs)[2], size_t count,
                    const uint32_t (*ranges)[3], size_t rows);
#endif
