#include <stdint.h>
#include <stddef.h>
#include "cases.inc"

int venus_runtime_record(const uint8_t *, size_t, uint32_t);

int main(void)
{
    const uint8_t *p = rows[0] + 1;
    if (venus_runtime_record(NULL, 48, 1) != -1 ||
        venus_runtime_record(p, 48, 0) != -1 ||
        venus_runtime_record(p, 48, 257) != -1 ||
        venus_runtime_record(p, SIZE_MAX, 1) != -1)
        return 1;
    for (size_t n = 0; n <= 49; ++n)
        if (n != 48 && venus_runtime_record(p, n, 1) != -1)
            return 1;
    for (size_t i = 0; i < sizeof rows / sizeof rows[0]; ++i)
        if (venus_runtime_record(rows[i]+1, 48, 1) != (int)rows[i][0]-1)
            return 2;
    return 0;
}
