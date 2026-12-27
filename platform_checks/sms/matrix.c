#include <stdint.h>

int venus_sms_conflicts(uint32_t, uint32_t, uint32_t, uint32_t,
                        uint32_t, uint32_t, uint32_t);

static const struct {
    uint32_t limit, before, previous, after, current, completed, indicated;
    int result;
} cases[] = {
#include "oracle.inc"
};

int main(void)
{
    for (unsigned i = 0; i < sizeof cases / sizeof cases[0]; ++i)
        if (venus_sms_conflicts(cases[i].limit, cases[i].before, cases[i].previous,
                                cases[i].after, cases[i].current, cases[i].completed,
                                cases[i].indicated) != cases[i].result)
            return 1;
    return 0;
}
