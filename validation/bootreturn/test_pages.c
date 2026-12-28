#include "vectors.h"

unsigned long long venus_page_effect(unsigned, unsigned, unsigned, unsigned);

int main(void)
{
    for (unsigned i = 0; i < sizeof cases / sizeof *cases; ++i) {
        const struct sample *s = cases + i;
        unsigned long long result = venus_page_effect(s->previous, s->current,
                                                     s->minimum, s->scenario);
        if (result != s->expected) return s->expected ? 41 : 42;
    }
    return 0;
}
