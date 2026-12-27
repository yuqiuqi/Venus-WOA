#include "diff.h"

int venus_ucsi_diff(const uint8_t *before, size_t initial_size,
                    const uint8_t *reply, size_t reply_size,
                    const uint8_t *after, size_t final_size)
{
    if (!before || !reply || !after || initial_size != 48 ||
        reply_size != 50 || final_size != 48)
        return -1;
    if (reply[0] != 0 || reply[1] != 48)
        return -1;

    /* Even fields come from the payload. Odd fields are retained. */
    static const uint8_t end[] = {2, 4, 8, 16, 32, 48};
    int mask = 0;
    unsigned pos = 0;
    for (unsigned field = 0; field < 6; ++field) {
        const uint8_t *source = (field & 1u) ? before : reply + 2;
        for (; pos < end[field]; ++pos) {
            if (after[pos] != source[pos])
                mask |= 1 << field;
        }
    }
    return mask;
}
