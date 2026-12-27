#include <stdint.h>

int venus_temperature_conflicts(uint32_t word);

static const struct {
    uint32_t word;
    int mask;
} cases[] = {
#include "oracle.inc"
};

int main(void)
{
    for (unsigned i=0; i<sizeof cases/sizeof cases[0]; ++i)
        if (venus_temperature_conflicts(cases[i].word) != cases[i].mask)
            return 1;
    return 0;
}
