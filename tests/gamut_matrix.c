#include "../tools/gamut.h"
#include <gamut.inc>

int main(void)
{
    uint8_t storage[34] = {0};
    uint8_t *p = storage + 1;
    if (venus_white_inside(NULL, 32) != -1)
        return 1;
    for (size_t length = 0; length <= 33; ++length)
        if (length != 32 && venus_white_inside(p, length) != -1)
            return 2;
    if (venus_white_inside(p, SIZE_MAX) != -1)
        return 2;
    for (size_t i = 0; i < sizeof(rows)/sizeof(rows[0]); ++i) {
        for (size_t j = 0; j < 32; ++j)
            p[j] = rows[i].data[j];
        if (venus_white_inside(p, 32) != rows[i].expected)
            return 3;
    }
    return 0;
}
