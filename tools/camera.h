#ifndef VENUS_CAMERA_H
#define VENUS_CAMERA_H
#include <stddef.h>
#include <stdint.h>

/* Compare a readable 40-byte LE capability copy against a separately selected
 * DT slot. Return -1 on bad input, otherwise a mismatch bit per word in ABI
 * order. Zero is structural agreement only. No camera or calibration access. */
int venus_camera_diff(const uint8_t *record, size_t bytes, uint32_t slot);
#endif
