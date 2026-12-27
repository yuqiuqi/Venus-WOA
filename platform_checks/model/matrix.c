#include <stddef.h>
#include <stdint.h>

int venus_battery_shape(unsigned, unsigned, const uint8_t *, size_t);

static const struct {
    unsigned profile, field, size;
    int expected;
    uint8_t frame[145];
} cases[] = {
#include "oracle.inc"
};

int main(void)
{
    uint8_t buffer[146] = {0};
    if (venus_battery_shape(1, 3, NULL, 144) != -1 ||
        venus_battery_shape(2, 1, NULL, 24) != -1 ||
        venus_battery_shape(1, 3, buffer, SIZE_MAX) != -1)
        return 2;
    for (size_t i = 0; i < sizeof cases / sizeof cases[0]; ++i) {
        for (size_t j = 0; j < 145; ++j)
            buffer[j+1] = cases[i].frame[j];
        if (venus_battery_shape(cases[i].profile, cases[i].field,
                                buffer+1, cases[i].size) != cases[i].expected)
            return 1;
    }
    return 0;
}
