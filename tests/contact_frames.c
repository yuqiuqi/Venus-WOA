#include "../integration/contact_frame.h"

typedef struct venus_contacts frame;
static const struct {
    frame before;
    uint8_t events[88];
    size_t bytes;
    int count;
    frame after;
} cases[] = {
#include "frames.inc"
};

static int same(const frame *a, const frame *b)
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
    frame state = {0};
    const frame empty = {0};
    const uint8_t down[8] = {0x13, 1, 5, 32};
    const uint8_t up[8] = {0x33, 1, 255, 255, 255};
    if (venus_contact_frame(NULL, down, 8, &state) != -1 ||
        venus_contact_frame(&state, NULL, 8, &state) != -1 ||
        venus_contact_frame(&state, down, 8, NULL) != -1 ||
        venus_contact_frame(&state, down, SIZE_MAX, &state) != -1 ||
        !same(&state, &empty))
        return 2;
    if (venus_contact_frame(&state, down, 8, &state) != 1 || state.tip != 1 ||
        venus_contact_frame(&state, up, 8, &state) != 1 || state.tip ||
        state.reported != 1 || state.xy[0] != 0x50002u ||
        venus_contact_frame(&state, down, 8, &state) != 1 || state.tip != 1)
        return 3;
    for (size_t i = 0; i < sizeof cases / sizeof cases[0]; ++i) {
        const frame *before = &cases[i].before;
        frame out = {1, 1, {42}};
        const frame sentinel = {1, 1, {42}};
        int got = venus_contact_frame(before, cases[i].events, cases[i].bytes, &out);
        if (got != cases[i].count)
            return 4;
        if (!same(&out, got < 0 ? &sentinel : &cases[i].after))
            return 5;
        out = *before;
        if (venus_contact_frame(&out, cases[i].events, cases[i].bytes, &out) != got ||
            !same(&out, got < 0 ? before : &cases[i].after))
            return 6;
    }
    return 0;
}
