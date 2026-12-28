#include "dfps.h"

/* Independent layout probe. No input is cast to this type. */
struct slot_probe { uint32_t flag, rate, opaque[3]; };
struct record_probe { uint32_t count; struct slot_probe slots[16]; };
_Static_assert(sizeof(struct record_probe) == 324 &&
               offsetof(struct record_probe, slots) == 4 &&
               sizeof(struct slot_probe) == 20 &&
               offsetof(struct slot_probe, rate) == 4, "unexpected ABI");

static const struct {
    uint8_t pad, raw[324];
    uint64_t rate;
    int expected;
} cases[] = {
#include "frames.inc"
};

int main(void)
{
    if (venus_dfps_diff(NULL, 324, 7) != -1)
        return 1;
    const size_t sizes[] = {0, 3, 4, 24, 323, 325, 1u << 20, SIZE_MAX};
    for (size_t i = 0; i < sizeof sizes / sizeof *sizes; ++i)
        if (venus_dfps_diff(cases[0].raw, sizes[i], 7) != -1)
            return 2;
    for (size_t i = 0; i < sizeof cases / sizeof *cases; ++i)
        if (venus_dfps_diff(cases[i].raw, 324, cases[i].rate) != cases[i].expected)
            return 3;
    return 0;
}
