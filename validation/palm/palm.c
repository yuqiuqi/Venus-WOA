#include "palm.h"

int venus_palm_batch(unsigned state, unsigned path, const uint8_t *data, size_t bytes)
{
    if (state > 15 || path > 1 || !data || bytes < 8 || bytes > 256 ||
        bytes != 8u * (1u + (data[7] & 31u)))
        return -1;

    unsigned skip = 4u << path;
    unsigned flags = 0;
    for (size_t i = 0; i < bytes; i += 8) {
        const uint8_t *event = data + i;
        if (state & skip) {
            state &= ~skip;
            flags |= 2048;
        } else if (event[0] == 0) {
            flags |= 1024;
            break;
        } else if (event[0] == 0x53 && event[1] == 2 && event[2] == 24) {
            state |= skip;
        } else if (event[0] == 0x43 && event[1] == 10 && event[2] <= 1) {
            if ((state & 1u) != event[2]) {
                state ^= 1;
                state |= 2;
                flags += 16;
            }
        } else {
            return -1;
        }
    }
    return (int)(state | flags);
}
