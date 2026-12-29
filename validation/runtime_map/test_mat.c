#include <stdint.h>
#include <stddef.h>
#include "mat_cases.inc"

int venus_mat_partition(const uint8_t *, size_t, uint32_t, size_t, const uint8_t *, size_t);

static void put(uint8_t *p, uint32_t v)
{
    for (unsigned i = 0; i < 4; ++i)
        p[i] = (uint8_t)(v >> (8*i));
}

static int limits(void)
{
    static uint8_t table[16+4097*48];
    static uint8_t parents[4097*48];
    const uint32_t sizes[] = {1, 3, 4095, 4096, 4097};
    put(table, 2);
    put(table+8, 48);
    for (unsigned i = 0; i < 4097; ++i) {
        uint8_t *p = table+16+i*48;
        put(p, 6);
        put(p+8, i*4096);
        put(p+24, 1);
        put(p+32, 0x4000);
        p[39] = 0x80;
        for (unsigned j = 0; j < 48; ++j)
            parents[i*48+j] = p[j];
    }
    for (size_t i = 0; i < sizeof sizes / sizeof sizes[0]; ++i) {
        const uint32_t n = sizes[i];
        const int expected = n <= 4096;
        put(table+4, n);
        put(parents+24, 1);
        if (venus_mat_partition(parents, n*48, 1, 48, table, 16+n*48) != expected)
            return 0;
        put(parents+24, n);
        if (venus_mat_partition(parents, 48, 1, 48, table, 16+n*48) != expected)
            return 0;
    }
    return 1;
}

int main(void)
{
    const uint8_t *map = rows[0]+1, *mat = rows[0]+1+96;
    if (venus_mat_partition(NULL, 96, 1, 48, mat, 112) ||
        venus_mat_partition(map, 96, 1, 48, NULL, 112) ||
        venus_mat_partition(map, 96, 257, 48, mat, 112) ||
        venus_mat_partition(map, 96, 1, 40, mat, 112) ||
        venus_mat_partition(map, SIZE_MAX, 1, 48, mat, 112) ||
        venus_mat_partition(map, 96, 1, 48, mat, SIZE_MAX))
        return 41;
    for (size_t n = 0; n < 112; ++n)
        if (venus_mat_partition(map, 96, 1, 48, mat, n) ||
            (n < 96 && venus_mat_partition(map, n, 1, 48, mat, 112)))
            return 41;
    for (size_t i = 0; i < sizeof rows / sizeof rows[0]; ++i)
        if (venus_mat_partition(rows[i]+1, 96, 1, 48, rows[i]+97, 112) != rows[i][0])
            return 42;
    return limits() ? 0 : 43;
}
