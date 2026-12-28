#include <stddef.h>
#include <stdint.h>

int venus_zone_pair(const char *, size_t, uint32_t, uint32_t, uint32_t);

/* Detached, simultaneous reference observations only. Name is eight
 * readable bytes. Supply five readable 32-bit _STA results in order
 * TZ59, TZ38, MBS2, MSKN, PCI6. Reject missing evidence before calling.
 * -1 means invalid or inconsistent. Diagnostic bits only, no policy. */
int venus_thermal_targets(const char *name, size_t length, uint32_t plst,
                          uint32_t prp6, const uint32_t *status, size_t count)
{
    if (!status || count != 5)
        return -1;
    int zone = venus_zone_pair(name, length, plst, status[0], status[1]);
    if (zone != 38 && zone != 59 && zone != -2)
        return -1;

    uint32_t modem = plst == 1 ? 0u : 15u;
    uint32_t port = prp6 == 1 ? 15u : 0u;
    if (status[2] != modem || status[3] != modem || status[4] != port)
        return -1;

    int flags = zone == -2 ? 1 : 0;
    if (status[1]) {
        if (!status[3])
            flags |= 2;
        if (!status[4])
            flags |= 4;
    }
    return flags;
}
