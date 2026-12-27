#include "extent.h"

static const struct {
    struct mode mode;
    uint64_t base;
    venus_span query;
    int expected;
} cases[] = {
#include "frames.inc"
};

int main(void)
{
    if (venus_display_extent(NULL, cases[0].base, cases[0].query) != -1)
        return 1;
    for (size_t i = 0; i < sizeof cases / sizeof cases[0]; ++i)
        if (venus_display_extent(&cases[i].mode, cases[i].base, cases[i].query)
            != cases[i].expected)
            return 2;
    return 0;
}
