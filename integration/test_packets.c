#include "touch_packet.h"

static const struct {
    struct venus_contacts before;
    uint8_t events[88];
    size_t bytes;
    int result;
    struct venus_contacts after;
    uint8_t packet[62];
} rows[] = {
#include "packets.inc"
};

static int same(const struct venus_contacts *a, const struct venus_contacts *b)
{
    if (a->tip != b->tip || a->reported != b->reported)
        return 0;
    for (unsigned i = 0; i < 10; ++i)
        if (a->xy[i] != b->xy[i])
            return 0;
    return 1;
}

int main(void)
{
    uint8_t buf[64];
    for (unsigned i = 0; i < sizeof buf; ++i)
        buf[i] = 0xa5;
    struct venus_contacts state = {0};
    const struct venus_contacts idle = {0};
    const uint8_t down[8] = {0x13, 1};
    if (venus_touch_max(NULL, 2) != -1 ||
        venus_touch_packet(NULL, down, 8, buf, 62) != -1 ||
        venus_touch_packet(&state, NULL, 8, buf, 62) != -1 ||
        venus_touch_packet(&state, down, SIZE_MAX, buf, 62) != -1 ||
        venus_touch_packet(&state, down, 8, NULL, 62) != -1 ||
        venus_touch_packet(&state, down, 8, buf, SIZE_MAX) != -1 ||
        venus_touch_max(buf, SIZE_MAX) != -1)
        return 2;
    for (size_t n = 0; n <= 64; ++n) {
        if ((n != 62 && venus_touch_packet(&state, down, 8, buf, n) != -1) ||
            (n != 2 && venus_touch_max(buf, n) != -1))
            return 2;
    }
    for (unsigned i = 0; i < sizeof buf; ++i)
        if (buf[i] != 0xa5 || !same(&state, &idle))
            return 3;
    if (venus_touch_max(buf + 1, 2) != 2 || buf[0] != 0xa5 || buf[1] != 2 ||
        buf[2] != 10)
        return 4;
    for (unsigned i = 3; i < sizeof buf; ++i)
        if (buf[i] != 0xa5)
            return 4;
    for (size_t i = 0; i < sizeof rows / sizeof rows[0]; ++i) {
        state = rows[i].before;
        for (unsigned j = 0; j < sizeof buf; ++j)
            buf[j] = 0xa5;
        int rc = venus_touch_packet(&state, rows[i].events, rows[i].bytes, buf + 1, 62);
        if (rc != rows[i].result || buf[0] != 0xa5 || buf[63] != 0xa5)
            return 5;
        if (!same(&state, rc < 0 ? &rows[i].before : &rows[i].after))
            return 6;
        for (unsigned j = 0; j < 62; ++j)
            if (buf[j+1] != (rc < 0 ? 0xa5 : rows[i].packet[j]))
                return 7;
    }
    /* ID 9 moves to the first collection after ID 0's lift frame. */
    const uint8_t pair[16] = {0x13, 1, 5, 32, 0, 0, 0, 0, 0x13, 0x91, 6, 48};
    const uint8_t lift[8] = {0x33, 1, 255, 255, 255};
    const uint8_t move[8] = {0x23, 0x91, 7, 64};
    state = idle;
    if (venus_touch_packet(&state, pair, 16, buf, 62) != 62 || buf[61] != 2 ||
        venus_touch_packet(&state, lift, 8, buf, 62) != 62 || buf[61] != 2 ||
        buf[1] || buf[2] || buf[3] != 5 || buf[5] != 2 ||
        buf[7] != 1 || buf[8] != 9 || buf[9] != 6 || buf[11] != 3 ||
        venus_touch_packet(&state, move, 8, buf, 62) != 62 || buf[61] != 1 ||
        buf[1] != 1 || buf[2] != 9 || buf[3] != 7 || buf[5] != 4)
        return 8;
    for (unsigned i = 7; i < 61; ++i)
        if (buf[i])
            return 9;
    return 0;
}
