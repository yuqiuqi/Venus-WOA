#ifndef VENUS_STATUS_EVENTS_H
#define VENUS_STATUS_EVENTS_H
#include <stddef.h>
#include <stdint.h>

/* Synthetic, independently paired legacy GET_CONNECTOR_STATUS reply.
 * Only isolated command completion with no connector indication.
 * Return -1 for outside profile. Otherwise project change predicates:
 * 1 PDOs, 2 power level, 4 MiCode mode handler, 8 Linux v6.12 mode
 * handler, 16 partner change. No validation of remaining seven bytes. */
int venus_status_events(uint32_t cci, const uint8_t *status, size_t count);
#endif
