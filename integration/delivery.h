#ifndef VENUS_DELIVERY_H
#define VENUS_DELIVERY_H
#include "contact_frame.h"

/* Detached serialized simulation only. Start at zero with trusted idle input.
 * Caller owns stable disjoint storage and serializes every transition. Never
 * import, edit or reuse a session. Keep the packet alive through teardown. */
enum venus_delivery_phase {
    VENUS_WAIT, VENUS_READY, VENUS_CALL, VENUS_CALL_READY, VENUS_STOP
};
struct venus_delivery {
    enum venus_delivery_phase phase;
    uint32_t serial;
    struct venus_contacts accepted;
    struct venus_contacts candidate;
    uint8_t packet[62];
};

/* Zero means the transition succeeded. Only a successful stage reserves
 * one simulated call with the current packet and serial. A successful
 * return records local acceptance only. Any -1 ends this session. */
int venus_ready(struct venus_delivery *d);
int venus_stage(struct venus_delivery *d, const uint8_t *events, size_t bytes);
int venus_return(struct venus_delivery *d, uint32_t serial, uint32_t status);
int venus_gap(struct venus_delivery *d);
#endif
