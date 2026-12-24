#include "../tools/buttons.h"
#include <buttons.inc>

int main(void)
{
    if (venus_button_diff(NULL, 26) != -1)
        return 2;
    for (size_t n = 0; n <= 27; ++n)
        if (n != 26 && venus_button_diff(rows[1].values, n) != -1)
            return 3;
    if (venus_button_diff(rows[1].values, SIZE_MAX) != -1)
        return 3;
    for (size_t i = 0; i < sizeof(rows)/sizeof(rows[0]); ++i) {
        int got = venus_button_diff(rows[i].values, 26);
        if (got != rows[i].expected)
            return rows[i].expected < 0 ? 4 : 5;
    }
    return 0;
}
