#include "../tools/camera.h"
#include <camera.inc>

int main(void)
{
    uint8_t storage[42];
    uint8_t *p = storage + 1;
    if (venus_camera_diff(NULL, 40, 0) != -1)
        return 1;
    for (size_t i = 0; i < sizeof(records)/sizeof(records[0]); ++i) {
        const uint8_t *src = records[i].data;
        unsigned slot = records[i].slot;
        for (unsigned j = 0; j < 40; ++j)
            p[j] = src[j];
        if (venus_camera_diff(p, 40, slot) != 0)
            return 2;
        for (size_t len = 0; len <= 41; ++len)
            if (len != 40 && venus_camera_diff(p, len, slot) != -1)
                return 3;
        if (venus_camera_diff(p, SIZE_MAX, slot) != -1 ||
            venus_camera_diff(p, 40, 4) != -1 || venus_camera_diff(p, 40, UINT32_MAX) != -1)
            return 3;
        for (unsigned bit = 0; bit < 320; ++bit) {
            p[bit / 8] ^= (uint8_t)(1u << (bit % 8));
            if (venus_camera_diff(p, 40, slot) != (1 << (bit / 32)))
                return 4;
            p[bit / 8] = src[bit / 8];
        }
        for (unsigned mask = 0; mask < 1024; ++mask) {
            for (unsigned j = 0; j < 10; ++j)
                p[4*j] = (uint8_t)(src[4*j] ^ ((mask >> j) & 1u));
            if (venus_camera_diff(p, 40, slot) != (int)mask)
                return 5;
        }
    }
    for (size_t i = 0; i < sizeof(records)/sizeof(records[0]); ++i) {
        const uint8_t *src = records[i].data;
        unsigned slot = records[i].slot;
        for (unsigned j = 0; j < 4; ++j)
            if (venus_camera_diff(src, 40, j) != differences[slot][j])
                return 6;
    }
    return 0;
}
