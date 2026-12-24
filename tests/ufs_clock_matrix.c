/* The Python oracle supplies complete normalized sample records. */
#include "../tools/ufs_clock.h"
#include <profiles.inc>

int main(void)
{
    uint8_t copy[145];
    if (venus_ufs_clocks(NULL, 144))
        return 1;
    for (size_t p = 0; p < sizeof(profiles) / sizeof(profiles[0]); ++p) {
        for (size_t i = 0; i < 144; ++i)
            copy[i] = profiles[p][i];
        copy[144] = 0;
        if (!venus_ufs_clocks(copy, 144))
            return 2;
        for (size_t size = 0; size <= 145; ++size)
            if (size != 144 && venus_ufs_clocks(copy, size))
                return 3;
        for (size_t i = 0; i < 144; ++i) {
            for (unsigned bit = 0; bit < 8; ++bit) {
                copy[i] ^= (uint8_t)(1u << bit);
                if (venus_ufs_clocks(copy, 144))
                    return 4;
                copy[i] ^= (uint8_t)(1u << bit);
            }
        }
    }
    return 0;
}
