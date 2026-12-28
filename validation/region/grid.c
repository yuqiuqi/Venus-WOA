/* Test only. Compare two distinct synthetic encodings at equal numeric X/Y. */
#include "../../tools/finger.h"
#include "../press/press.h"
#include "axes.inc"

static unsigned regions(unsigned x, unsigned y)
{
    unsigned result = 0;
    if (x > 588 && x < 852 && y > 2358 && y < 2622)
        result |= 1;
    if (x > 342 && x < 738 && y > 1742 && y < 2071)
        result |= 2;
    if (x > 426 && x < 654 && y > 1803 && y < 2031)
        result |= 4;
    return result;
}

int main(void)
{
    unsigned counts[8] = {0};
    unsigned outside = 0;
    uint8_t event[16] = {0x53, 2, 24, 0, 0, 0, 0, 1};
    uint8_t finger[8] = {0x10, 1};
    for (unsigned y = 0; y < 4096; ++y) {
        for (unsigned x = 0; x < 4096; ++x) {
            unsigned packed = x | (y << 12);
            finger[2] = (uint8_t)packed;
            finger[3] = (uint8_t)(packed >> 8);
            finger[4] = (uint8_t)(packed >> 16);
            event[3] = (uint8_t)x;
            event[4] = (uint8_t)(x >> 8);
            event[5] = (uint8_t)y;
            event[6] = (uint8_t)(y >> 8);
            struct venus_press raw;
            if (venus_press_decode(0, 0, event, sizeof event, &raw) || raw.x != x || raw.y != y)
                return 1;
            int64_t sample = venus_finger(finger, sizeof finger);
            if (x >= 1440 || y >= 3200) {
                if (sample != -1)
                    return 2;
                ++outside;
                continue;
            }
            if (sample < 0 || (uint32_t)sample != (((uint32_t)raw.x << 16) | raw.y))
                return 3;
            unsigned mask = regions(raw.x, raw.y);
            if (mask != (axis_x[x] & axis_y[y]))
                return 4;
            ++counts[mask];
        }
    }
    if (outside != 12169216 || counts[0] != 4409271 || counts[1] != 69169 ||
        counts[2] != 78031 || counts[6] != 51529)
        return 5;
    return 0;
}
