#include "delivery.h"
#include "touch_packet.h"

int venus_gap(struct venus_delivery *d)
{
    if (d)
        d->phase = VENUS_STOP;
    return -1;
}

int venus_ready(struct venus_delivery *d)
{
    if (!d)
        return -1;
    if (d->phase == VENUS_WAIT)
        d->phase = VENUS_READY;
    else if (d->phase == VENUS_CALL)
        d->phase = VENUS_CALL_READY;
    else
        return venus_gap(d);
    return 0;
}

int venus_stage(struct venus_delivery *d, const uint8_t *events, size_t bytes)
{
    if (!d || d->phase != VENUS_READY || d->serial == UINT32_MAX)
        return venus_gap(d);
    struct venus_contacts next = d->accepted;
    if (venus_touch_packet(&next, events, bytes, d->packet, sizeof d->packet) != 62)
        return venus_gap(d);
    d->candidate = next;
    ++d->serial;
    d->phase = VENUS_CALL;
    return 0;
}

int venus_return(struct venus_delivery *d, uint32_t serial, uint32_t status)
{
    if (!d || (d->phase != VENUS_CALL && d->phase != VENUS_CALL_READY) ||
        d->serial != serial || status != 0)
        return venus_gap(d);
    d->accepted = d->candidate;
    d->phase = d->phase == VENUS_CALL_READY ? VENUS_READY : VENUS_WAIT;
    return 0;
}
