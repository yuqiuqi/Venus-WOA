#include "diff.h"

static const struct {
    uint8_t initial[48], envelope[50], final[48];
    int expected;
} rows[] = {
#include "frames.inc"
};

int main(void)
{
    uint8_t a[51], b[53], c[51];
    for (size_t i = 0; i < sizeof rows / sizeof rows[0]; ++i) {
        for (size_t j = 0; j < 48; ++j) {
            a[j+1] = rows[i].initial[j];
            c[j+1] = rows[i].final[j];
        }
        for (size_t j = 0; j < 50; ++j)
            b[j+1] = rows[i].envelope[j];
        if (!i) {
            if (venus_ucsi_diff(NULL, 48, b+1, 50, c+1, 48) != -1 ||
                venus_ucsi_diff(a+1, 48, NULL, 50, c+1, 48) != -1 ||
                venus_ucsi_diff(a+1, 48, b+1, 50, NULL, 48) != -1)
                return 1;
            for (size_t n = 0; n <= 52; ++n) {
                size_t s = n == 52 ? SIZE_MAX : n;
                if ((s != 48 && (venus_ucsi_diff(a+1, s, b+1, 50, c+1, 48) != -1 ||
                                 venus_ucsi_diff(a+1, 48, b+1, 50, c+1, s) != -1)) ||
                    (s != 50 && venus_ucsi_diff(a+1, 48, b+1, s, c+1, 48) != -1))
                    return 2;
            }
        }
        if (venus_ucsi_diff(a+1, 48, b+1, 50, c+1, 48) != rows[i].expected)
            return 3;
    }
    return 0;
}
