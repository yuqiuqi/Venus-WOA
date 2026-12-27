#ifndef VENUS_TOUCH_PACKET_H
#define VENUS_TOUCH_PACKET_H
#include "contact_frame.h"

/* Synthetic parallel profile only. Supply disjoint readable event and
 * writable state and output spans. Follow the contact_frame.h continuity
 * rules. Use the exact output length, 62 for input and 2 for maximum.
 * Success returns bytes written. Failure returns -1 without committing
 * either output. After a gap or rejection, require independent resync. */
int venus_touch_packet(struct venus_contacts *state, const uint8_t *events,
                       size_t bytes, uint8_t *out, size_t length);
int venus_touch_max(uint8_t *out, size_t length);
#endif
