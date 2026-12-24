#include "../tools/nfc.h"
#include <nfc_cases.inc>

/* An independent wire encoder supplies four complete examples. Each slot
 * admits one profile, even when a different slot has the same length. */
int main(void)
{
    for (unsigned s = 0; s < 4; ++s) {
        uint8_t *p = cases[s].bytes;
        size_t n = cases[s].size;
        if (!venus_nfc_matches(s, p, n))
            return 2;
        if (venus_nfc_matches(s, NULL, n) || venus_nfc_matches(s, p, SIZE_MAX))
            return 3;
        for (size_t j = 0; j <= 66; ++j)
            if (j != n && venus_nfc_matches(s, p, j))
                return 4;
        for (unsigned j = 0; j < 5; ++j)
            if (j != s && venus_nfc_matches(j, p, n))
                return 5;
        if (venus_nfc_matches(UINT32_MAX, p, n))
            return 5;
        for (size_t j = 0; j < n; ++j) {
            uint8_t old = p[j];
            for (unsigned v = 0; v < 256; ++v) {
                p[j] = (uint8_t)v;
                if (v != old && venus_nfc_matches(s, p, n))
                    return 6;
            }
            p[j] = old;
        }
    }
    return 0;
}
