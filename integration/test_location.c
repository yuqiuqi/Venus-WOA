#include "location.h"

static const struct {
    uint8_t bytes[20];
    int result;
} cases[] = {
#include "locations.inc"
};

int main(void)
{
    if (venus_location(NULL, 20) != -1 ||
        venus_location(cases[0].bytes, SIZE_MAX) != -1)
        return 1;
    for (unsigned n = 0; n <= 64; ++n)
        if (n != 20 && venus_location(cases[0].bytes, n) != -1)
            return 2;
    for (unsigned i = 0; i < sizeof cases / sizeof cases[0]; ++i) {
        uint8_t copy[21];
        for (unsigned j = 0; j < 20; ++j)
            copy[j+1] = cases[i].bytes[j];
        if (venus_location(copy+1, 20) != cases[i].result)
            return 3;
    }
    return 0;
}
