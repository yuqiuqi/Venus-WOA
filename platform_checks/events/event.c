#include <stddef.h>
#include <stdint.h>

/* Offline comparison of one isolated LE notification payload. Positive
 * results denote common dispatch destinations only. No cache updates. */
int venus_event_compare(const uint8_t *p, size_t size)
{
    if (!p || size != 4)
        return -1;
    int extended = p[1] | p[2] | p[3];
    switch (p[0]) {
    case 0x50:
        return extended ? -1 : -2;
    case 0x81:
    case 0x83:
        return -2;
    default:
        break;
    }

    int target;
    switch (p[0]) {
    case 0x30:
    case 0x80:
        target = 1;
        break;
    case 0x32:
        target = 2;
        break;
    case 0x34:
        target = 3;
        break;
    default:
        return -1;
    }
    if (extended)
        return -2;
    return target;
}
