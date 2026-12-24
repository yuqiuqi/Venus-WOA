#include "../tools/finger.h"
#include <samples.inc>

int main(void)
{
    if (venus_finger(NULL, 8) != -1)
        return 2;
    for (size_t n = 0; n <= 9; ++n)
        if (n != 8 && venus_finger(rows[0].data, n) != -1)
            return 5;
    if (venus_finger(rows[0].data, SIZE_MAX) != -1)
        return 5;
    for (size_t i = 0; i < sizeof(rows) / sizeof(rows[0]); ++i) {
        int64_t got = venus_finger(rows[i].data, 8);
        if (got != rows[i].want)
            return rows[i].want < 0 ? 3 : 4;
    }
    return 0;
}
