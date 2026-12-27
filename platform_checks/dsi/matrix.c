#include <stdint.h>
#include <stddef.h>

int venus_dsi_ranges(const uint32_t *, size_t);

static const struct {
    uint32_t cells[16];
    int expected;
} cases[] = {
#include "oracle.inc"
};

int main(void)
{
    if (venus_dsi_ranges(NULL, 16) != -1 ||
        venus_dsi_ranges(cases[0].cells, 15) != -1 ||
        venus_dsi_ranges(cases[0].cells, 17) != -1 ||
        venus_dsi_ranges(cases[0].cells, SIZE_MAX) != -1)
        return 2;
    for (size_t i = 0; i < sizeof cases / sizeof cases[0]; ++i)
        if (venus_dsi_ranges(cases[i].cells, 16) != cases[i].expected)
            return 1;
    return 0;
}
