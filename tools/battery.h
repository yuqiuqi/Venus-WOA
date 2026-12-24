#ifndef VENUS_BATTERY_H
#define VENUS_BATTERY_H
#include <stddef.h>
#include <stdint.h>

/* Local trace labels, never sent to a device. One isolated transaction.
 * Input spans must be readable for their declared lengths. delay_ms is
 * measured from observed request to inbound sample on one monotonic clock.
 * Return -1 for rejected evidence or an uninterpreted 32-bit word.
 * No unit conversion, freshness guarantee or suitability for control. */
enum venus_trace_label {
    VENUS_MICODE_ROUTER_UP = 1,
    VENUS_CAPACITY_PENDING = 2,
    VENUS_TEMPERATURE_PENDING = 3,
    VENUS_INBOUND = 4,
    VENUS_LOG_CHANNEL = 5,
    VENUS_UNKNOWN_ABI = 6,
    VENUS_LINK_DOWN = 7,
    VENUS_CACHED = 8
};

int64_t venus_battery_sample(const uint8_t *events, size_t count, uint64_t delay_ms,
                             const uint8_t *frame, size_t size);
#endif
