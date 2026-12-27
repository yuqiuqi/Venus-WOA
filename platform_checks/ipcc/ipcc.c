#include <stddef.h>
#include <stdint.h>

static uint32_t cell(const uint8_t *p)
{
    return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) |
           ((uint32_t)p[2] << 8) | p[3];
}

/* The caller resolves the IPCC provider and concatenates exactly four
 * properties: remote PID, interrupt parent, interrupts and mboxes.
 * Returns the selected profile's packed identifier, or -1 on mismatch. */
int venus_ipcc_key(const uint8_t *p, size_t size, uint32_t provider)
{
    if (!p || size != 32 || !provider || provider == UINT32_MAX)
        return -1;
    uint32_t pid = cell(p), irq = cell(p + 4), client = cell(p + 8);
    uint32_t signal = cell(p + 12), trigger = cell(p + 16), box = cell(p + 20);
    if (irq != provider || box != provider ||
        client != cell(p + 24) || signal != cell(p + 28))
        return -1;

    if (client == 16) {
        if (pid != 8 || signal != 0 || trigger != 4)
            return -1;
    } else {
        if ((signal != 0 && signal != 2) || trigger != 1)
            return -1;
        if (!((pid == 1 && client == 2) || (pid == 2 && client == 3) ||
              (pid == 3 && client == 4) || (pid == 5 && client == 6)))
            return -1;
    }
    return (int)((client << 16) | signal);
}
