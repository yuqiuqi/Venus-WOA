#include <stdint.h>
#include <stddef.h>
#include "cases.inc"

int venus_xm_shape(unsigned, const uint8_t *, size_t);
int64_t venus_xm_attempts(const uint64_t *, size_t);

int main(void)
{
    uint8_t frame[26] = {0};
    uint8_t *p = frame+1;
    p[0] = 10;
    p[1] = 128;
    p[4] = 1;
    p[8] = 80;
    p[12] = 59;
    if (venus_xm_shape(1, NULL, 24) || venus_xm_shape(1, p, SIZE_MAX) ||
        venus_xm_shape(0, p, 24) || venus_xm_shape(257, p, 24))
        return 41;
    for (size_t n = 0; n <= 25; ++n)
        if (n != 24 && venus_xm_shape(1, p, n))
            return 41;
    p[12] = 60;
    if (venus_xm_shape(0, p, 24) || venus_xm_shape(257, p, 24) ||
        venus_xm_shape(3, p, 24) || venus_xm_shape(258, p, 24))
        return 41;
    for (unsigned profile = 1; profile <= 2; ++profile) {
        for (unsigned id = 0; id < 256; ++id) {
            p[12] = (uint8_t)id;
            if (venus_xm_shape(profile, p, 24) != (id == profile+58))
                return 42;
        }
        p[12] = (uint8_t)(profile+58);
        for (unsigned bit = 0; bit < 192; ++bit) {
            p[bit/8] ^= (uint8_t)(1u << (bit%8));
            if (venus_xm_shape(profile, p, 24) != (bit >= 128 && bit < 160))
                return 42;
            p[bit/8] ^= (uint8_t)(1u << (bit%8));
        }
    }
    const uint64_t zero[32] = {0};
    if (venus_xm_attempts(NULL, 1) != -1 || venus_xm_attempts(zero, 0) != -1 ||
        venus_xm_attempts(zero, 32) != -1 || venus_xm_attempts(zero, SIZE_MAX) != -1)
        return 43;
    for (size_t i = 0; i < sizeof rows / sizeof rows[0]; ++i)
        if (venus_xm_attempts(rows[i].time, rows[i].n) != rows[i].expected)
            return 44;
    return 0;
}
