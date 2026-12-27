#ifndef VENUS_CONTACT_FRAME_H
#define VENUS_CONTACT_FRAME_H
#include <stddef.h>
#include <stdint.h>

/* A logical, unpacked comparison result, never a HID or device buffer.
 * Bit i names slot i. xy[i] is X in bits 31:16, Y in bits 15:0. */
struct venus_contacts {
    uint16_t tip;
    uint16_t reported;
    uint32_t xy[10];
};

/* One externally delimited frame of 1..10 ordinary finger changes.
 * Require a known idle zero state or the last successful output, trusted
 * continuity, full readable spans and writable output. Output can alias
 * the previous state exactly. Events must not overlap either structure.
 * Return reported count including lifts, or -1 with no output change.
 * After any rejection or gap discard continuity until independently reset. */
int venus_contact_frame(const struct venus_contacts *previous, const uint8_t *events,
                        size_t bytes, struct venus_contacts *out);
#endif
