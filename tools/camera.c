#include "camera.h"

int venus_camera_diff(const uint8_t *record, size_t bytes, uint32_t slot)
{
    /* Slot, secure field, pitch, roll, yaw, actuator, EEPROM, OIS, flash, PHY.
     * A missing link differs from subdevice zero. */
    static const uint32_t expected[4][10] = {
        {0, 0, 0, 90, 180, 0, 0, 0, 0, 2},
        {1, 0, 0, 270, 0, UINT32_MAX, 1, UINT32_MAX, UINT32_MAX, 5},
        {2, 0, 0, 90, 180, UINT32_MAX, 2, UINT32_MAX, 1, 3},
        {3, 0, 0, 90, 180, 1, 3, UINT32_MAX, 2, 4}
    };
    if (!record || bytes != 40 || slot >= 4)
        return -1;
    int difference = 0;
    for (unsigned i = 0; i < 10; ++i) {
        const uint8_t *p = record + 4*i;
        uint32_t value = p[0] | ((uint32_t)p[1] << 8) |
                         ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
        if (value != expected[slot][i])
            difference |= 1 << i;
    }
    return difference;
}
