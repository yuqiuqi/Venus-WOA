#include "../tools/rtc.h"
#include <rtc.inc>

int main(void)
{
    /* Deliberately use an offset byte span. */
    uint8_t buffer[18] = {0};
    uint8_t *p = buffer + 1;
    p[0] = 0xe3;
    p[1] = 7;
    p[2] = 1;
    p[3] = 1;
    if (venus_efi_calendar(NULL, 16))
        return 2;
    for (size_t n = 0; n <= 17; ++n)
        if (n != 16 && venus_efi_calendar(p, n))
            return 3;
    if (venus_efi_calendar(p, SIZE_MAX))
        return 3;
    for (size_t i = 0; i < sizeof(rows)/sizeof(rows[0]); ++i) {
        int result = venus_efi_calendar(rows[i].data, 16);
        if (result != rows[i].expected)
            return result ? 4 : 5;
    }
    for (int zone = -32768; zone <= 32767; ++zone) {
        unsigned encoded = (uint16_t)zone;
        p[12] = (uint8_t)encoded;
        p[13] = (uint8_t)(encoded >> 8);
        int expected = (zone >= -1440 && zone <= 1440) || zone == 2047;
        if (venus_efi_calendar(p, 16) != expected)
            return 6;
    }
    p[12] = p[13] = 0;
    for (unsigned y = 0; y < 400; ++y) {
        p[0] = (uint8_t)(1900 + y);
        p[1] = (uint8_t)((1900 + y) >> 8);
        for (unsigned m = 1; m <= 12; ++m) {
            p[2] = (uint8_t)m;
            for (unsigned d = 0; d <= 32; ++d) {
                p[3] = (uint8_t)d;
                if (venus_efi_calendar(p, 16) != (d && d <= lengths[y][m-1]))
                    return 7;
            }
        }
    }
    return 0;
}
