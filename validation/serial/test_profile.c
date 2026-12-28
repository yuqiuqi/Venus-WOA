/* Only the offline test sees the independently compiled examples. */
#include "vectors.h"

unsigned venus_serial_profile(const unsigned char *, unsigned);

int main(void)
{
    unsigned char b[40] = {0};
    if (venus_serial_profile(0, 28) || venus_serial_profile(0, 31)) return 43;
    for (unsigned k = 0; k < 3; ++k) {
        unsigned n = sizes[k];
        for (unsigned i = 0; i < n; ++i) b[i+1] = vectors[k][i];
        if (venus_serial_profile(b+1, n) != k+1) return 41;
        for (unsigned j = 0; j < sizeof b; ++j)
            if (j != n && venus_serial_profile(b+1, j)) return 43;
        for (unsigned i = 0; i < n; ++i) {
            for (unsigned x = 1; x <= 255; ++x) {
                b[i+1] ^= (unsigned char)x;
                unsigned want = i == 3 && k < 2 && x == 3 ? 2-k : 0;
                if (venus_serial_profile(b+1, n) != want) return 42;
                b[i+1] ^= (unsigned char)x;
            }
        }
    }
    return 0;
}
