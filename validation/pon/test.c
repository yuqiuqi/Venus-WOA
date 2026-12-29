#include <stdint.h>
#include <stddef.h>
#include "cases.inc"

int64_t venus_pon_record(const uint8_t *, size_t, unsigned, unsigned);
int venus_restart_field(unsigned);
int venus_pon_indicators(int64_t);

int main(void)
{
    uint8_t empty[117] = {0};
    if (venus_pon_record(NULL, 117, 75, 0) != -1 ||
        venus_pon_record(empty, SIZE_MAX, 75, 0) != -1 ||
        venus_pon_record(empty, 117, 75, 29) != -1 ||
        venus_pon_record(empty, 117, 75, 256) != -1 ||
        venus_pon_record(empty, 117, 331, 0) != -1 ||
        venus_restart_field(256) != -1 || venus_restart_field(UINT32_MAX) != -1)
        return 41;
    for (unsigned n = 0; n <= 118; ++n)
        if (venus_pon_record(empty, n, 75, 0) != (n == 117 ? 0 : -1))
            return 41;
    for (unsigned p = 0; p < 256; ++p) {
        if (venus_restart_field(p) != (int)(p / 2))
            return 42;
        if (p < 75 || p > 191) {
            if (venus_pon_record(ring, 117, p, 0) != -1)
                return 43;
            continue;
        }
        for (unsigned j = 0; j < 29; ++j)
            if (venus_pon_record(ring, 117, p, j) != expected[p-75][j])
                return 44;
    }
    empty[116] = 255;
    if (venus_pon_record(empty, 117, 191, 28) != 0 ||
        venus_pon_record(empty, 117, 190, 0) != 0xff000000LL)
        return 44;
    if (venus_pon_indicators(-1) != -1 || venus_pon_indicators(0x100060083LL) != -1 ||
        venus_pon_indicators(0x08060083) != -1 || venus_pon_indicators(0x07060083) != 1 ||
        venus_pon_indicators(0x00010083) != -1 || venus_pon_indicators(0) != -1)
        return 42;
    for (unsigned data = 0; data <= 65535; ++data) {
        int flags = (data / 4096 % 2) * 2 + (data / 32768) * 4;
        if (venus_pon_indicators(0x04060000U + data) != (data == 131) ||
            venus_pon_indicators(0x03090000U + data) != flags)
            return 42;
    }
    return 0;
}
