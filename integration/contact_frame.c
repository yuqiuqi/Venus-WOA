#include "contact_frame.h"
#include "../tools/finger.h"

int venus_contact_frame(const struct venus_contacts *previous, const uint8_t *events,
                        size_t bytes, struct venus_contacts *out)
{
    if (!previous || !events || !out || !bytes || bytes > 80 || bytes % 8)
        return -1;
    if (previous->reported > 1023 || (previous->tip & ~previous->reported))
        return -1;

    struct venus_contacts next = *previous;
    next.reported = next.tip;
    for (unsigned i = 0; i < 10; ++i) {
        unsigned bit = 1u << i;
        uint32_t xy = previous->xy[i];
        if ((xy >> 16) >= 1440 || (xy & 65535u) >= 3200 ||
            (!(previous->reported & bit) && xy))
            return -1;
        if (!(next.tip & bit))
            next.xy[i] = 0;
    }

    unsigned seen = 0;
    for (size_t at = 0; at < bytes; at += 8) {
        const uint8_t *event = events + at;
        unsigned slot = event[1] >> 4;
        if (slot >= 10 || (event[1] & 15) != 1)
            return -1;
        unsigned bit = 1u << slot;
        if (seen & bit)
            return -1;
        seen |= bit;
        if ((event[0] >> 4) == 3) {
            if (!(next.tip & bit))
                return -1;
            next.tip = (uint16_t)(next.tip & ~bit);
        } else {
            int64_t value = venus_finger(event, 8);
            if (value < 0)
                return -1;
            int entering = (value >> 48) == 1;
            if (entering == !!(next.tip & bit))
                return -1;
            next.tip = (uint16_t)(next.tip | bit);
            next.xy[slot] = (uint32_t)value;
        }
    }
    next.reported = (uint16_t)(next.reported | seen);
    int count = 0;
    for (unsigned bits = next.reported; bits; bits >>= 1)
        count += (int)(bits & 1);
    *out = next;
    return count;
}
