#include <stdint.h>
#include <stddef.h>
#include "cases.inc"

int venus_zone_pair(const char *, size_t, uint32_t, uint32_t, uint32_t);

int main(void)
{
    const char mtp[] = "MTP08350";
    if (venus_zone_pair(NULL, 8, 2, 0, 15) != -1 ||
        venus_zone_pair(mtp, 7, 2, 0, 15) != -1 ||
        venus_zone_pair(mtp, 9, 2, 0, 15) != -1 ||
        venus_zone_pair(mtp, SIZE_MAX, 2, 0, 15) != -1)
        return 1;
    char name[8];
    for (size_t i = 0; i < 8; ++i) {
        for (size_t j = 0; j < 8; ++j)
            name[j] = mtp[j];
        name[i] = 0;
        if (venus_zone_pair(name, 8, 2, 0, 15) != -1)
            return 2;
    }
    for (size_t i = 0; i < sizeof rows / sizeof rows[0]; ++i) {
        for (size_t j = 0; j < sizeof flags / sizeof flags[0]; ++j) {
            for (size_t k = 0; k < sizeof flags / sizeof flags[0]; ++k) {
                int actual = venus_zone_pair(rows[i].name, 8, rows[i].subtype, flags[j], flags[k]);
                if (actual != rows[i].expected[j][k])
                    return 3;
            }
        }
    }
    return 0;
}
