#include <stdint.h>
#include <stddef.h>

/* Synthetic 117-byte FIFO slice only, excluding the separate pointer.
 * Preserve all slot positions, including empty and unknown records. */
int64_t venus_pon_record(const uint8_t *ring, size_t bytes, unsigned push, unsigned slot)
{
    if (!ring || bytes != 117 || slot >= 29 || push < 75 || push > 191)
        return -1;
    unsigned cursor = push - 75 + 1 + 4 * slot;
    uint32_t record = 0;
    for (unsigned i = 0; i < 4; ++i) {
        record = (record << 8) | ring[cursor % 117];
        ++cursor;
    }
    return (int64_t)record;
}

/* A separate provider byte. Never pass a pre-decoded cell. */
int venus_restart_field(unsigned raw)
{
    return raw > 255 ? -1 : (int)(raw >> 1);
}

/* Selected markers for two event types. No marker establishes safety. */
int venus_pon_indicators(int64_t record)
{
    if (record < 0 || record > 0x07ffffff)
        return -1;
    unsigned event = (unsigned)(record >> 16) & 255U;
    unsigned payload = (unsigned)record & 65535U;
    if (event == 6)
        return payload == 0x0083;
    if (event == 9)
        return ((payload & 0x1000U) ? 2 : 0) | ((payload & 0x8000U) ? 4 : 0);
    return -1;
}
