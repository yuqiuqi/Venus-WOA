#include "drain.h"

static const struct {
    unsigned profile;
    uint32_t words[7];
    uint8_t frame[24];
    int result;
} rows[] = {
#include "drain.inc"
};

int main(void)
{
    const uint32_t *v = rows[0].words;
    const uint8_t *p = rows[0].frame;
    if (venus_drain(1, NULL, 7, p, 24) != -1 ||
        venus_drain(1, v, 7, NULL, 24) != -1 ||
        venus_drain(1, v, SIZE_MAX, p, 24) != -1 ||
        venus_drain(1, v, 7, p, SIZE_MAX) != -1)
        return 1;
    for (unsigned n = 0; n <= 144; ++n) {
        if (n != 7 && venus_drain(1, v, n, p, 24) != -1)
            return 2;
        if (n != 24 && venus_drain(1, v, 7, p, n) != -1)
            return 2;
    }
    for (unsigned i = 0; i < sizeof rows / sizeof rows[0]; ++i) {
        uint8_t copy[25];
        for (unsigned j = 0; j < 24; ++j)
            copy[1+j] = rows[i].frame[j];
        if (venus_drain(rows[i].profile, rows[i].words, 7, copy+1, 24) != rows[i].result)
            return 3;
    }
    return 0;
}
