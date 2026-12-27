#include "audit.h"
#include "../../tools/storage.h"

int venus_route_hits(const struct venus_route *routes, size_t total,
                     const struct venus_stream *streams, size_t n)
{
    if (!routes || !streams || total != 4 || !n || n > 128)
        return -1;
    unsigned seen = 0;
    int result = 0;
    for (size_t i = 0; i < total; ++i) {
        const struct venus_route *r = routes+i;
        if ((r->component != 1 && r->component != 2) || r->count ||
            r->reference != 48 || r->flags)
            return -1;
        uint32_t base = r->component == 1 ? 0x81030000u : 0x86030000u;
        if (r->input != base && r->input != base+1)
            return -1;
        unsigned slot = (r->component-1)*2 + (r->input-base);
        if (seen & (1u << slot))
            return -1;
        seen |= 1u << slot;
        for (size_t j = 0; j < i; ++j)
            if (routes[j].output == r->output)
                return -1;

        int hit = 0;
        for (size_t j = 0; j < n; ++j) {
            const struct venus_stream *s = streams+j;
            if (s->label < 1 || s->label > 3)
                return -1;
            int match = venus_mask_match(s->id, s->mask, r->output);
            if (match < 0)
                return -1;
            if (match)
                hit = hit ? 4 : (int)s->label;
        }
        result |= hit << (4*slot);
    }
    return result;
}
