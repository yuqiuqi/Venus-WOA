#include <stddef.h>
#include <stdint.h>

static uint32_t word(const uint8_t *p)
{
    return p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) |
           ((uint32_t)p[3] << 24);
}

/* A detached compact MBIM slot mapping response only. Each result bit
 * corresponds to an executor and is set if its physical slot is 1. */
int venus_slot_map(uint32_t slots, uint32_t executors, uint32_t concurrency,
                   const uint8_t *data, size_t length)
{
    if (!data || slots > 2 || !executors || executors > slots ||
        !concurrency || concurrency > executors)
        return -1;
    if (length != 4u + 12u * executors || word(data) != executors)
        return -1;
    if (word(data + 8) != 4)
        return -1;
    uint32_t first = word(data + 4);
    if (executors == 1) {
        uint32_t slot = word(data + 12);
        return first == 12 && slot < slots ? (int)slot : -1;
    }

    uint32_t second = word(data + 12);
    if (word(data + 16) != 4 ||
        !((first == 20 && second == 24) || (first == 24 && second == 20)))
        return -1;
    uint32_t low = word(data + 20);
    uint32_t high = word(data + 24);
    if (low >= slots || high >= slots || low == high)
        return -1;
    return first == 20 ? (int)(low + 2 * high) : (int)(high + 2 * low);
}
