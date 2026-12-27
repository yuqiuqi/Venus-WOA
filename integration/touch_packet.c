#include "touch_packet.h"

int venus_touch_max(uint8_t *out, size_t length)
{
    if (!out || length != 2)
        return -1;
    out[0] = 2;
    out[1] = 10;
    return 2;
}

int venus_touch_packet(struct venus_contacts *state, const uint8_t *events,
                       size_t bytes, uint8_t *out, size_t length)
{
    if (!out || length != 62)
        return -1;
    struct venus_contacts next;
    int count = venus_contact_frame(state, events, bytes, &next);
    if (count < 1 || count > 10)
        return -1;

    out[0] = 1;
    unsigned at = 1;
    for (unsigned id = 0; id < 10; ++id) {
        if (!(next.reported & (1u << id)))
            continue;
        uint32_t xy = next.xy[id];
        out[at++] = (uint8_t)((next.tip >> id) & 1u);
        out[at++] = (uint8_t)id;
        out[at++] = (uint8_t)(xy >> 16);
        out[at++] = (uint8_t)(xy >> 24);
        out[at++] = (uint8_t)xy;
        out[at++] = (uint8_t)(xy >> 8);
    }
    while (at < 61)
        out[at++] = 0;
    out[61] = (uint8_t)count;
    *state = next;
    return 62;
}
