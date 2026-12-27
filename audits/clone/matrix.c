#include <stddef.h>
#include <stdint.h>
#include "clone.inc"

int venus_clone_observation(const uint32_t *words, size_t count);

int main(void)
{
    if (venus_clone_observation(NULL, 7) != -1)
        return 1;
    for (size_t n = 0; n <= 8; ++n)
        if (n != 7 && venus_clone_observation(rows[0].v, n) != -1)
            return 2;
    if (venus_clone_observation(rows[0].v, SIZE_MAX) != -1)
        return 2;
    for (size_t i = 0; i < sizeof(rows) / sizeof(rows[0]); ++i)
        if (venus_clone_observation(rows[i].v, 7) != rows[i].expected)
            return 3;
    return 0;
}
