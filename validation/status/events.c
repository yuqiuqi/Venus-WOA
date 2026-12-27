#include "events.h"

int venus_status_events(uint32_t cci, const uint8_t *status, size_t count)
{
    if (!status || count != 9 || cci != 0x80000900u)
        return -1;
    if ((status[0] & 0x19u) || (status[1] & 0x24u))
        return -1;

    int result = 0;
    if (status[0] & 0x20u)
        result |= 1;
    if (status[0] & 0x40u)
        result |= 2;
    if (status[0] & 0x04u)
        result |= 4;
    if (status[0] & 0x44u)
        result |= 8;
    if (status[1] & 0x08u)
        result |= 16;
    return result;
}
