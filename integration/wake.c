#include "wake.h"
#include "venus_offline.h"

int venus_wake_line(uint32_t gsi, const uint32_t (*pairs)[2], size_t count,
                    const uint32_t (*ranges)[3], size_t rows)
{
    if (gsi < 32 || gsi > 1019 || !pairs || !count || count > 168)
        return -1;

    int answer = -2;
    for (size_t i = 0; i < count; ++i) {
        uint32_t line = pairs[i][0], pin = pairs[i][1];
        if (line > 202 || pin > 167)
            return -1;
        for (size_t j = 0; j < i; ++j)
            if (pairs[j][0] == line || pairs[j][1] == pin)
                return -1;
        int spi = venus_pdc_spi(ranges, rows, pin);
        if (spi < 0)
            return -1;
        if ((uint32_t)spi + 32 == gsi)
            answer = line >= 52 && line <= 59 ? -3 : (int)line;
    }
    return answer;
}
