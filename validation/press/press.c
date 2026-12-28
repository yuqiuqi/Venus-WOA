#include "press.h"
#include "../palm/palm.h"

static uint16_t word(const uint8_t *p)
{
    return (uint16_t)(p[0] | ((unsigned)p[1] << 8));
}

int venus_press_decode(unsigned state, unsigned path, const uint8_t *data,
                       size_t bytes, struct venus_press *out)
{
    if (!out || venus_palm_batch(state, path, data, bytes) < 0)
        return -1;
    if (state & (4u << path))
        return -1;

    const uint8_t *pair = NULL;
    for (size_t at = 0; at < bytes; at += 8) {
        if (!data[at])
            break;
        /* After palm validation the only dispatched classes are
         * pocket status and the exact long-press marker. */
        if (data[at] == 0x53) {
            if (pair || bytes - at < 16)
                return -1;
            pair = data + at;
            at += 8;
        }
    }
    if (!pair)
        return -1;
    out->x = word(pair + 3);
    out->y = word(pair + 5);
    out->area = word(pair + 8);
    out->overlap = word(pair + 10);
    return 0;
}
