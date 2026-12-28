#include "roots.h"

int venus_root_view(const struct venus_root *rows, size_t count)
{
    if (!rows || count != 7)
        return -1;
    unsigned seen = 0, result = 0;
    for (size_t i = 0; i < count; ++i) {
        const struct venus_root *r = &rows[i];
        if (r->segment >= 7 || r->firmware > 2)
            return -1;
        unsigned bit = 1u << r->segment;
        if (seen & bit)
            return -1;
        seen |= bit;
        unsigned visible = r->prp == 1;
        if (r->status != (visible ? 15u : 0u))
            return -1;
        if (visible != (r->segment == 0))
            result |= bit;
        if (!r->firmware)
            result |= bit << 16;
        else if (visible != (r->firmware == 2))
            result |= bit << 8;
    }
    return (int)result;
}
