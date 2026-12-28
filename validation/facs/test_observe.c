#include <stddef.h>
#include <stdint.h>

/* Fixtures generated from independent Python field offsets and arithmetic. */
#include "cases.inc"

uint64_t venus_facs_observe(const uint8_t *, size_t, uint64_t, const uint8_t *,
                            size_t, const uint8_t *, size_t);

int main(void)
{
    for (size_t i = 0; i < sizeof tests / sizeof tests[0]; ++i) {
        const struct sample *s = &tests[i];
        const uint8_t *f = s->nulls & 1 ? NULL : s->fadt;
        const uint8_t *r = s->nulls & 2 ? NULL : s->raw;
        const uint8_t *c = s->nulls & 4 ? NULL : s->copy;
        if (venus_facs_observe(f, s->fn, s->address, r, s->rn, c, s->cn) != s->expected)
            return s->expected ? 41 : 42;
    }
    return 0;
}
