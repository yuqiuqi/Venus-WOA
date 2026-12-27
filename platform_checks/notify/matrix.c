#include <stddef.h>
#include <stdint.h>

int venus_notify_delta(const uint32_t *, size_t);

static const struct {
    uint32_t facts[11];
    unsigned count;
    int expected;
} cases[] = {
#include "oracle.inc"
};

int main(void)
{
    uint32_t input[13] = {1,1};
    if (venus_notify_delta(NULL,6) != -1 || venus_notify_delta(input,SIZE_MAX) != -1)
        return 1;
    for (unsigned n = 0; n <= 13; ++n) {
        int expected = n == 6 ? 0 : n == 11 ? 64 : -1;
        if (venus_notify_delta(input,n) != expected)
            return 1;
    }
    input[0] = input[1] = 0;
    if (venus_notify_delta(input,6) != -1 || venus_notify_delta(input,11) != -1)
        return 3;
    for (size_t i=0; i<sizeof cases/sizeof cases[0]; ++i)
        if (venus_notify_delta(cases[i].facts,cases[i].count) != cases[i].expected)
            return 2;
    return 0;
}
