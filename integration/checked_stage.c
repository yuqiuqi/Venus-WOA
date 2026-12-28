#include "checked_stage.h"
#include "touch_packet.h"

int venus_stage_checked(struct venus_delivery *d, const uint8_t *events, size_t bytes)
{
    if (!d || d->phase != VENUS_READY || d->serial == UINT32_MAX)
        return venus_gap(d);

    /* At READY the previous submission either succeeded or never existed.
     * Reuse the candidate only after validating this invariant. */
    if (d->candidate.tip != d->accepted.tip ||
        d->candidate.reported != d->accepted.reported)
        return venus_gap(d);
    for (unsigned i = 0; i < 10; ++i)
        if (d->candidate.xy[i] != d->accepted.xy[i])
            return venus_gap(d);

    if (venus_touch_packet(&d->candidate, events, bytes, d->packet, sizeof d->packet) != 62)
        return venus_gap(d);
    ++d->serial;
    d->phase = VENUS_CALL;
    return 0;
}
