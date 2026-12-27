#include "fifo.h"

int venus_fifo(struct venus_read head, struct venus_read tail,
               uint8_t *out, size_t length)
{
    if (!out || head.status != 1 || head.size != 9 || !head.data)
        return -1;
    size_t extra = (head.data[8] & 31u) * 8u;
    if (length != 8 + extra)
        return -1;
    if (extra) {
        if (tail.status != 1 || tail.size != extra + 1 || !tail.data)
            return -1;
    } else if (tail.status != 0 || tail.size || tail.data) {
        return -1;
    }
    for (size_t i = 0; i < 8; ++i)
        out[i] = head.data[i + 1];
    for (size_t i = 0; i < extra; ++i)
        out[8 + i] = tail.data[i + 1];
    return (int)length;
}
