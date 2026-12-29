#include <stdint.h>
#include <stddef.h>
#include "mat_cases.inc"

int venus_mat_partition(const uint8_t *, size_t, uint32_t, size_t, const uint8_t *, size_t);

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
    return 0;
}
