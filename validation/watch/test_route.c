/* Only detached, big-endian three-cell specifiers. */
#include "vectors.h"

unsigned long long venus_route(unsigned, const unsigned char *, unsigned);

int main(void)
{
    unsigned char b[17] = {0};
    if (venus_route(1, 0, 12) || venus_route(2, 0, 12)) return 43;
    for (unsigned i = 0; i < sizeof cases / sizeof *cases; ++i) {
        for (unsigned j = 0; j < 12; ++j) b[1+j] = cases[i].raw[j];
        unsigned long long x = venus_route(cases[i].domain, b+1, 12);
        if (x != cases[i].expected) return cases[i].expected ? 41 : 42;
        if (x)
            for (unsigned n = 0; n <= 16; ++n)
                if (n != 12 && venus_route(cases[i].domain, b+1, n)) return 43;
    }
    return 0;
}
