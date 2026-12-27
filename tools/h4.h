#ifndef VENUS_H4_H
#define VENUS_H4_H
#include <stddef.h>
#include <stdint.h>

/* A readable, unpadded copy starting at a known packet boundary.
 * Positive: first event or ACL frame size including type, ignoring any suffix.
 * 0: incomplete. -1: null or outside this profile. -2: possible QCA IBS byte.
 * Neither negative value authorizes skipping bytes or changing power state. */
int venus_h4_prefix(const uint8_t *p, size_t bytes);
#endif
