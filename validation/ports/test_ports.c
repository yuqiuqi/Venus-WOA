#include "ports.h"

static const struct {
    uint8_t prior[32], event[16], after[32];
    uint32_t ucs, cfsa;
    int expected;
} cases[] = {
#include "frames.inc"
};

int main(void)
{
    const uint8_t *p = cases[0].prior, *e = cases[0].event, *a = cases[0].after;
    if (venus_port_diff(NULL,32,e,16,a,32,0,0) != -1 ||
        venus_port_diff(p,32,NULL,16,a,32,0,0) != -1 ||
        venus_port_diff(p,32,e,16,NULL,32,0,0) != -1)
        return 1;
    const size_t sizes[] = {0, 1, 15, 16, 17, 31, 32, 33, SIZE_MAX};
    for (size_t i = 0; i < sizeof sizes / sizeof *sizes; ++i) {
        size_t n = sizes[i];
        if ((n != 32 && venus_port_diff(p,n,e,16,a,32,0,0) != -1) ||
            (n != 16 && venus_port_diff(p,32,e,n,a,32,0,0) != -1) ||
            (n != 32 && venus_port_diff(p,32,e,16,a,n,0,0) != -1))
            return 2;
    }
    for (size_t i = 0; i < sizeof cases / sizeof *cases; ++i)
        if (venus_port_diff(cases[i].prior,32,cases[i].event,16,cases[i].after,32,
                            cases[i].ucs,cases[i].cfsa) != cases[i].expected)
            return 3;
    uint8_t prior[32] = {0}, event[16] = {1}, after[32] = {2,2};
    for (unsigned old = 0; old < 256; ++old)
        for (unsigned value = 0; value < 256; ++value) {
            prior[2] = after[2] = (uint8_t)old;
            event[1] = after[17] = (uint8_t)value;
            if (venus_port_diff(prior,32,event,16,after,32,160,old) != 0 ||
                venus_port_diff(prior,32,event,16,after,32,160,value) !=
                    (old == value ? 0 : 32))
                return 4;
        }
    return 0;
}
