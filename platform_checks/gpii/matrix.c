#include <stdint.h>

int venus_gpi_observation(unsigned, unsigned, uint32_t, uint32_t, uint32_t);

static const struct {
    unsigned profile, direction;
    uint32_t tx, rx, same;
    int expected;
} cases[] = {
#include "oracle.inc"
};

int main(void)
{
    for (unsigned i = 0; i < sizeof cases / sizeof *cases; ++i) {
        if (venus_gpi_observation(cases[i].profile, cases[i].direction,
                                  cases[i].tx, cases[i].rx, cases[i].same)
            != cases[i].expected)
            return 1;
    }
    return 0;
}
