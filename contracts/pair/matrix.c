#include <stdint.h>
#include <stddef.h>
#include "cases.inc"

int venus_gpio_pair(const uint8_t *, size_t, const uint8_t *, size_t);

int main(void)
{
    const uint8_t *p = cases[0].p;
    if (venus_gpio_pair(NULL, 35, p, 35) != -1 ||
        venus_gpio_pair(p, 35, NULL, 35) != -1 ||
        venus_gpio_pair(p, 35, p, SIZE_MAX) != -1)
        return 1;
    for (unsigned i = 0; i < sizeof cases / sizeof cases[0]; ++i) {
        const uint8_t *a = cases[i].p;
        size_t n = cases[i].n;
        for (size_t k = 0; k < n; ++k)
            if (venus_gpio_pair(a, k, p, 35) != -1)
                return 1;
        for (unsigned j = 0; j < sizeof cases / sizeof cases[0]; ++j)
            if (venus_gpio_pair(a, n, cases[j].p, cases[j].n) != expected[i][j])
                return 2;
    }
    return 0;
}
