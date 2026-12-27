/* P02. Offline classification of one synthetic USB status reply.
 * The local trace is separate from the message. The caller must establish
 * channel, source profile, unbroken service generation, inbound direction
 * and one outstanding correlated observation. No transport or cache here. */
#include <stddef.h>
#include <stdint.h>

static uint32_t word(const uint8_t *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

/* Negative means reject. A nonnegative result is only a raw observation. */
int64_t venus_usb_observation(const uint8_t *trace, size_t length,
                              const uint8_t *frame, size_t size)
{
    if (!trace || !frame || length != 16 || size != 24)
        return -1;
    if ((trace[0] != 1 && trace[0] != 2) || trace[2] != 1 || trace[3] != 1)
        return -1;
    uint32_t generation = word(trace+4);
    if (!generation || generation != word(trace+8) || word(trace+12) >= 1000)
        return -1;
    uint32_t property;
    switch (trace[1]) {
    case 1:
        property = 0;
        break;
    case 2:
        property = trace[0] == 1 ? 7u : 6u;
        break;
    default:
        return -1;
    }
    if (word(frame) != 32778 || word(frame+4) != 1 ||
        word(frame+8) != 0x32 || word(frame+12) != property || word(frame+20) != 0)
        return -1;
    uint32_t value = word(frame+16);
    if (property == 0 && value > 1)
        return -1;
    return value;
}
