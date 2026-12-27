#include "ratio.h"

static const struct {
    unsigned profile;
    uint32_t words[5];
    uint8_t frame[48];
    int result;
} rows[] = {
#include "ratio.inc"
};

int main(void)
{
    const uint32_t *v = rows[0].words;
    const uint8_t *p = rows[0].frame;
    if (venus_ratio(1, NULL, 5, p, 48) != -1 ||
        venus_ratio(1, v, 5, NULL, 48) != -1 ||
        venus_ratio(1, v, SIZE_MAX, p, 48) != -1 ||
        venus_ratio(1, v, 5, p, SIZE_MAX) != -1)
        return 1;
    for (unsigned n = 0; n <= 144; ++n) {
        if (n != 5 && venus_ratio(1, v, n, p, 48) != -1)
            return 2;
        if (n != 48 && venus_ratio(1, v, 5, p, n) != -1)
            return 2;
    }
    for (unsigned i = 0; i < sizeof rows / sizeof rows[0]; ++i) {
        uint8_t copy[49];
        for (unsigned j = 0; j < 48; ++j)
            copy[1+j] = rows[i].frame[j];
        if (venus_ratio(rows[i].profile, rows[i].words, 5, copy+1, 48) != rows[i].result)
            return 3;
    }
    return 0;
}
