#include "checked_stage.h"

static int contacts(const struct venus_contacts *a, const struct venus_contacts *b)
{
    if (a->reported != b->reported || a->tip != b->tip)
        return 0;
    for (unsigned i = 0; i < 10; ++i)
        if (a->xy[i] != b->xy[i])
            return 0;
    return 1;
}

static int equal(const struct venus_delivery *a, const struct venus_delivery *b)
{
    for (unsigned i = 0; i < 62; ++i)
        if (a->packet[i] != b->packet[i])
            return 0;
    return a->serial == b->serial && a->phase == b->phase &&
           contacts(&a->accepted, &b->accepted) && contacts(&a->candidate, &b->candidate);
}

int main(void)
{
    uint8_t frame[80] = {0};
    for (unsigned i = 0; i < 10; ++i) {
        frame[8*i] = 0x13;
        frame[8*i+1] = (uint8_t)(16*i+1);
        frame[8*i+2] = (uint8_t)(7+i);
    }

    /* Inject a mismatch in the accepted copy only. The candidate remains
     * valid, so the decoder cannot conceal a missing equality check. */
    for (unsigned b = 0; b < 352; ++b) {
        struct venus_delivery d = {0};
        if (venus_ready(&d))
            return 46;
        if (b < 16)
            d.accepted.tip ^= (uint16_t)(1u << b);
        else if (b < 32)
            d.accepted.reported ^= (uint16_t)(1u << (b-16));
        else
            d.accepted.xy[(b-32)/32] ^= UINT32_C(1) << (b%32);
        struct venus_delivery copy = d;
        copy.phase = VENUS_STOP;
        if (venus_stage_checked(&d, frame, 8) != -1 || !equal(&copy, &d))
            return 41;
    }

    if (venus_stage_checked(NULL, NULL, 0) != -1)
        return 46;
    struct venus_delivery bad = {0};
    if (venus_stage_checked(&bad, frame, 8) != -1 || bad.phase != VENUS_STOP)
        return 42;
    struct venus_delivery full = {0};
    full.phase = VENUS_READY;
    full.serial = UINT32_MAX;
    if (venus_stage_checked(&full, frame, 8) != -1 || full.phase != VENUS_STOP ||
        full.serial != UINT32_MAX)
        return 42;

    /* A second submission must not touch an outstanding packet, even
     * after a reentrant credit and even when both contact copies agree. */
    for (unsigned ready = 0; ready < 2; ++ready) {
        struct venus_delivery d = {0};
        const uint8_t stationary[8] = {0x23, 1, 7};
        const uint8_t move[8] = {0x23, 1, 8};
        if (venus_ready(&d) || venus_stage_checked(&d, frame, 8) ||
            venus_return(&d, 1, 0) || venus_ready(&d) ||
            venus_stage_checked(&d, stationary, 8) || (ready && venus_ready(&d)))
            return 43;
        struct venus_delivery copy = d;
        copy.phase = VENUS_STOP;
        if (venus_stage_checked(&d, move, 8) != -1 || !equal(&copy, &d))
            return 44;
    }

    for (unsigned n = 1; n <= 10; ++n) {
        struct venus_delivery a = {0}, b = {0};
        for (unsigned kind = 1; kind <= 3; ++kind) {
            for (unsigned i = 0; i < n; ++i) {
                frame[8*i] = (uint8_t)(kind*16+3);
                frame[8*i+2] = (uint8_t)(kind*19+i);
            }
            if (venus_ready(&a) || venus_ready(&b))
                return 46;
            if (venus_stage(&a, frame, n*8) || venus_stage_checked(&b, frame, n*8) ||
                !equal(&a, &b))
                return 43;
            if (venus_return(&a, kind, 0) || venus_return(&b, kind, 0) || !equal(&a, &b))
                return 44;
        }
        if (venus_ready(&b))
            return 46;
        struct venus_delivery copy = b;
        copy.phase = VENUS_STOP;
        /* Repeated lift after all contacts were released. */
        if (venus_stage_checked(&b, frame, n*8) != -1 || !equal(&copy, &b))
            return 45;
    }
    return 0;
}
