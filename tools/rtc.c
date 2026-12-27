#include "rtc.h"

int venus_efi_calendar(const uint8_t *p, size_t bytes)
{
    static const unsigned days[] = {31,28,31,30,31,30,31,31,30,31,30,31};
    if (!p || bytes != 16)
        return 0;
    unsigned year = p[0] + 256u * p[1];
    unsigned month = p[2];
    if (year < 1900 || year > 9999 || month < 1 || month > 12)
        return 0;
    unsigned limit = days[month - 1];
    if (month == 2 && year % 4 == 0 && (year % 100 != 0 || year % 400 == 0))
        ++limit;
    if (!p[3] || p[3] > limit || p[4] >= 24 || p[5] >= 60 || p[6] >= 60)
        return 0;
    /* Offsets 7 and 15 are padding. */
    uint32_t ns = p[8] | ((uint32_t)p[9] << 8) | ((uint32_t)p[10] << 16) |
                  ((uint32_t)p[11] << 24);
    int zone = p[12] + 256 * p[13];
    if (zone >= 32768)
        zone -= 65536;
    return ns < 1000000000u && ((zone >= -1440 && zone <= 1440) || zone == 2047) &&
           (p[14] == 0 || p[14] == 1 || p[14] == 3);
}
