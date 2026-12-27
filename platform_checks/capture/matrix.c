#include <stdint.h>

int venus_capture_pair(uint32_t, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t);

static const struct {
    uint32_t w, h, fps, other_w, other_h, other_fps;
    int result;
} cases[] = {
#include "oracle.inc"
};

int main(void)
{
    for (unsigned i = 0; i < sizeof cases / sizeof cases[0]; ++i)
        if (venus_capture_pair(cases[i].w, cases[i].h, cases[i].fps,
                               cases[i].other_w, cases[i].other_h,
                               cases[i].other_fps) != cases[i].result)
            return 1;
    return 0;
}
