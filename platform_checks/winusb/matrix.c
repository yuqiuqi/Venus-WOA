#include <stdint.h>
#include <stddef.h>

int venus_winusb_profile(const uint8_t *, size_t, unsigned);

static const struct {
    uint8_t data[232];
    size_t length;
    unsigned expected_starts;
    int match;
} cases[] = {
#include "oracle.inc"
};

int main(void)
{
    if (venus_winusb_profile(NULL, 40, 1) ||
        venus_winusb_profile(cases[0].data, SIZE_MAX, 1))
        return 2;
    for (size_t i = 0; i < sizeof cases / sizeof cases[0]; ++i)
        if (venus_winusb_profile(cases[i].data, cases[i].length,
                                 cases[i].expected_starts) != cases[i].match)
            return 1;
    return 0;
}
