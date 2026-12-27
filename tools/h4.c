#include "h4.h"

int venus_h4_prefix(const uint8_t *p, size_t bytes)
{
    if (!p)
        return -1;
    if (bytes == 0)
        return 0;

    unsigned total;
    switch (p[0]) {
    case 4:
        if (bytes < 3)
            return 0;
        total = 3u + p[2];
        break;
    case 2: {
        if (bytes < 5)
            return 0;
        unsigned payload = p[3] + 256u * p[4];
        if (payload > 1021)
            return -1;
        total = 5u + payload;
        break;
    }
    case 0xfc:
    case 0xfd:
    case 0xfe:
        return -2;
    default:
        return -1;
    }
    return bytes < total ? 0 : (int)total;
}
