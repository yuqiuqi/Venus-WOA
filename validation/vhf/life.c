#include "life.h"

int venus_life(const uint16_t *events, size_t count)
{
    if (!events || !count || count > 64)
        return -1;
    enum { CREATED, STARTING, RUNNING, DELETING, CLEANED } phase = CREATED;
    unsigned ready = 0, submitting = 0, servicing = 0;
    unsigned reports = 0, features = 0;
    for (size_t i = 0; i < count; ++i) {
        unsigned kind = events[i] & 255u, id = events[i] >> 8;
        if (id && (kind < LIFE_SUBMIT || kind > LIFE_COMPLETED))
            return -1;
        if (kind >= LIFE_READY && kind <= LIFE_COMPLETED &&
            phase != STARTING && phase != RUNNING)
            return -1;
        switch (kind) {
        case LIFE_START:
            if (phase != CREATED) return -1;
            phase = STARTING;
            break;
        case LIFE_STARTED:
            if (phase != STARTING) return -1;
            phase = RUNNING;
            break;
        case LIFE_READY:
            if (ready) return -1;
            ready = 1;
            break;
        case LIFE_SUBMIT:
            if (!ready || submitting || id != reports + 1) return -1;
            ready = 0;
            submitting = ++reports;
            break;
        case LIFE_RETURNED:
            if (!submitting || id != submitting) return -1;
            submitting = 0;
            break;
        case LIFE_FEATURE:
            if (servicing || id != features + 1) return -1;
            servicing = ++features;
            break;
        case LIFE_COMPLETED:
            if (!servicing || id != servicing) return -1;
            servicing = 0;
            break;
        case LIFE_DELETE_WAIT:
            if ((phase != CREATED && phase != RUNNING) || submitting || servicing)
                return -1;
            phase = DELETING;
            break;
        case LIFE_CLEANED:
            if (phase != DELETING) return -1;
            phase = CLEANED;
            break;
        case LIFE_DELETED:
            return phase == CLEANED && i + 1 == count ? 1 : -1;
        default:
            return -1;
        }
    }
    return 0;
}
