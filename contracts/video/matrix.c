#include <stddef.h>
#include <stdint.h>
#include "synthetic.inc"

int venus_video_compare(const uint8_t *, size_t, uint32_t, uint32_t, uint32_t, uint32_t);

static int check(const uint8_t *p, size_t n)
{
    return venus_video_compare(p, n, 0x12345000, 0x2000, 318, 0x1234);
}

int main(void)
{
    if (check(NULL, 58) != -1 || check(sample, SIZE_MAX) != -1)
        return 1;
    for (size_t n = 0; n <= sizeof sample; ++n)
        if (check(sample, n) != (n == 58 ? 7 : -1))
            return 2;
    for (unsigned mask = 0; mask < 16; ++mask) {
        int result = venus_video_compare(sample, 58, 0x12345000 + ((mask & 1) << 16),
                                        0x2000 + ((mask & 2) << 16),
                                        318 + ((mask & 4) << 6), 0x1234 + ((mask & 8) << 5));
        int expected = (mask % 4 == 0) + ((mask & 4) ? 0 : 2) + ((mask & 8) ? 0 : 4);
        if (result != expected)
            return 3;
    }
    for (size_t i = 0; i < 58; ++i) {
        int expected = -1;
        if (i >= 4 && i < 12)
            expected = 6;
        if (i == 17 || i == 18)
            expected = 5;
        if (i == 44 || i == 45)
            expected = 3;
        sample[i] ^= 1;
        if (check(sample, 58) != expected)
            return 4;
        sample[i] ^= 1;
    }
    for (size_t i = 0; i < sizeof cases / sizeof cases[0]; ++i)
        if (check(cases[i].bytes, 58) != cases[i].expected)
            return 5;
    if (venus_video_compare(sample, 58, UINT32_MAX, 2, 318, 0) != -1 ||
        venus_video_compare(sample, 58, 0, 0, 318, 0) != -1 ||
        venus_video_compare(sample, 58, 1, 1, 988, 0) != -1 ||
        venus_video_compare(sample, 58, 1, 1, 0, 65536) != -1 ||
        venus_video_compare(sample, 58, UINT32_MAX, 1, 987, 65535) != 0)
        return 6;
    return 0;
}
