#include "geometry.h"
#include "cases.inc"

int main(void)
{
    for (size_t i = 0; i < sizeof cases / sizeof cases[0]; ++i) {
        const struct sample *s = &cases[i];
        struct venus_response c = {s->capacity, s->cn, s->cs, s->ck};
        struct venus_response a = {s->alignment, s->an, s->as, s->ak};
        struct venus_response u = {s->unit, s->un, s->us, s->uk};
        if (venus_geometry_consistent(&s->m, c, a, u) != s->expected)
            return s->expected ? 41 : 42;
        if (s->expected) {
            if (venus_geometry_consistent(NULL, c, a, u))
                return 43;
            c.data = NULL;
            if (venus_geometry_consistent(&s->m, c, a, u))
                return 43;
            c.data = s->capacity;
            u.data = NULL;
            if (venus_geometry_consistent(&s->m, c, a, u))
                return 43;
            u.data = s->unit;
            a.data = NULL;
            if (venus_geometry_consistent(&s->m, c, a, u))
                return 43;
        }
    }
    return 0;
}
