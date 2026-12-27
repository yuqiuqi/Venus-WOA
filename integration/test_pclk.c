#include "pclk.h"

static const struct {
    uint32_t words[5];
    int result;
} rows[] = {
#include "pclk.inc"
};

int main(void)
{
    const uint32_t *v = rows[0].words;
    if (venus_pclk(NULL, 5) != -1 || venus_pclk(v, 4) != -1)
        return 1;
    if (venus_pclk(v, SIZE_MAX) != -1)
        return 2;
    for (unsigned i = 0; i < sizeof rows / sizeof rows[0]; ++i)
        if (venus_pclk(rows[i].words, 5) != rows[i].result)
            return 3;
    return 0;
}
