#ifndef VENUS_GEOMETRY_H
#define VENUS_GEOMETRY_H
#include <stddef.h>
#include <stdint.h>

/* Project observations only. Never cast UEFI or Windows structures to these.
 * Use one fresh nonzero local ticket for a proven common whole LU and epoch.
 * Status zero denotes successful completion. Supply stable readable spans
 * of actual returned bytes, never requested or required lengths. */
struct venus_response {
    const uint8_t *data;
    size_t length;
    uint32_t status;
    uint64_t ticket;
};

struct venus_extent {
    uint64_t ticket, last, first_aligned;
    uint32_t revision, present, partition, block, ratio;
};

/* Capacity (32), alignment (28), unit descriptor fields 0x0a..0x12 (9).
 * One means numeric consistency only. Zero includes unknown and mismatch.
 * No address, partition, identity, recovery or safety authorization. */
int venus_geometry_consistent(const struct venus_extent *media,
                              struct venus_response capacity,
                              struct venus_response alignment,
                              struct venus_response unit);
#endif
