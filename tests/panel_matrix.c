#include "../tools/panel.h"
#include <samples.inc>

int main(void)
{
    if (venus_panel_us(NULL, 9) != -1)
        return 2;
    for (size_t n = 0; n <= 10; ++n)
        if (n != 9 && venus_panel_us(rows[0].fields, n) != -1)
            return 5;
    if (venus_panel_us(rows[0].fields, SIZE_MAX) != -1)
        return 5;
    for (size_t i = 0; i < sizeof(rows) / sizeof(rows[0]); ++i) {
        int64_t actual = venus_panel_us(rows[i].fields, 9);
        if (actual != rows[i].want)
            return rows[i].want < 0 ? 3 : 4;
    }
    return 0;
}
