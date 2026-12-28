#ifndef VENUS_ROOTS_H
#define VENUS_ROOTS_H

#include <stddef.h>
#include <stdint.h>

/* Detached observations at one boundary, one row per segment 0 through 6.
 * firmware is 0 for unknown, 1 for confirmed absent, 2 for observed present.
 * Require a stable readable array and trusted associations. Never infer
 * firmware observations from ACPI, DT or a requested configuration. */
struct venus_root {
    uint32_t segment, prp, status, firmware;
};

/* -1 rejects the snapshot. Otherwise seven-bit sets begin at bits
 * 0 (DT disagreement for 0/1, visible without DT counterpart for 2..6),
 * 8 (firmware disagrees with ACPI) and 16 (firmware unknown).
 * Zero cannot establish installation, link training or a working endpoint. */
int venus_root_view(const struct venus_root *rows, size_t count);
#endif
