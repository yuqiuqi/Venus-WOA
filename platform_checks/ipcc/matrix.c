#include <stddef.h>
#include <stdint.h>
#include "cases.inc"

int venus_ipcc_key(const uint8_t *, size_t, uint32_t);

int main(void)
{
    uint8_t row[32] = {0};
    row[3] = 3;
    row[11] = row[27] = 4;
    row[15] = row[31] = 2;
    row[19] = 1;
    static const uint32_t handles[] = {0, 1, 42, 0x12345678, UINT32_MAX - 1, UINT32_MAX};
    if (venus_ipcc_key(NULL, 32, 42) != -1)
        return 1;
    for (size_t i = 0; i < sizeof handles / sizeof handles[0]; ++i) {
        uint32_t h = handles[i];
        for (unsigned j = 0; j < 4; ++j)
            row[4+j] = row[20+j] = (uint8_t)(h >> (24 - 8*j));
        if (venus_ipcc_key(row, 32, h) != (h && h != UINT32_MAX ? 262146 : -1) ||
            venus_ipcc_key(row, 32, h ^ 1u) != -1 ||
            venus_ipcc_key(row, SIZE_MAX, h) != -1)
            return 1;
        for (size_t n = 0; n <= 33; ++n)
            if (n != 32 && venus_ipcc_key(row, n, h) != -1)
                return 1;
    }
    for (size_t i = 0; i < sizeof rows / sizeof rows[0]; ++i)
        if (venus_ipcc_key(rows[i].data, 32, 0x12345678) != rows[i].expected)
            return 2;
    return 0;
}
