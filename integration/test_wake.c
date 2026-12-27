#include "wake.h"
#include "wake.inc"

static int query(uint32_t gsi, const uint32_t (*map)[2], size_t n)
{
    return venus_wake_line(gsi, map, n, ranges, 13);
}

int main(void)
{
    static const uint32_t clash[][2] = {{169,70},{169,71},{170,71}};
    static const uint32_t repeated[][2] = {{169,70},{168,70}};
    static const uint32_t late_line[][2] = {{169,70},{170,71},{169,72}};
    static const uint32_t late_pin[][2] = {{169,70},{170,71},{171,70}};
    static const uint32_t invalid[][2] = {{203,70},{100,168},{UINT32_MAX,0},{0,UINT32_MAX}};
    static const uint32_t distinct[][2] = {{169,70},{170,71}};
    static const uint32_t sparse[][3] = {{70,520,1}};
    if (query(552, NULL, 1) != -1 || query(552, clash, 0) != -1 ||
        query(552, pairs, SIZE_MAX) != -1 || query(31, pairs, 1) != -1 ||
        query(1020, pairs, 1) != -1 || query(UINT32_MAX, pairs, 1) != -1 ||
        venus_wake_line(552, clash, 1, NULL, 1) != -1 ||
        venus_wake_line(552, distinct, 2, sparse, 1) != -1 ||
        venus_wake_line(552, clash+1, 1, sparse, 1) != -1)
        return 1;
    if (query(552, clash, 2) != -1 || query(552, repeated, 2) != -1 ||
        query(552, clash+1, 2) != -1)
        return 2;
    if (query(552, late_line, 3) != -1 || query(552, late_pin, 3) != -1)
        return 6;
    for (unsigned i = 0; i < 4; ++i)
        if (query(552, invalid+i, 1) != -1)
            return 3;
    for (unsigned line = 0; line <= 202; ++line) {
        const uint32_t one[][2] = {{line,70}};
        int want = line >= 52 && line <= 59 ? -3 : (int)line;
        if (query(552, one, 1) != want || query(520, one, 1) != -2)
            return 5;
    }
    for (unsigned gsi = 32; gsi < 1020; ++gsi)
        if (query(gsi, pairs, sizeof pairs / sizeof pairs[0]) != expected[gsi-32])
            return 4;
    return 0;
}
