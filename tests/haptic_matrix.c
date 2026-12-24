#include "../tools/haptic.h"
#include <haptic.inc>

int main(void)
{
    if (venus_haptic_diff(NULL, 96) != -1)
        return 2;
    for (size_t n = 0; n <= 97; ++n)
        if (n != 96 && venus_haptic_diff(rows[0].values, n) != -1)
            return 3;
    if (venus_haptic_diff(rows[0].values, SIZE_MAX) != -1)
        return 3;
    for (size_t i = 0; i < sizeof(rows)/sizeof(rows[0]); ++i) {
        int got = venus_haptic_diff(rows[i].values, 96);
        if (got != rows[i].expected)
            return rows[i].expected < 0 ? 4 : 5;
    }
    return 0;
}
