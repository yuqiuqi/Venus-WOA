/* Offline projection for one known controller and an already identified
 * ActiveBoth input. No ACPI calls, GPIO access or polarity changes. */
#include <stddef.h>
#include <stdint.h>

int venus_active_both(unsigned revision, unsigned mask, unsigned pin,
                      const uint64_t *package, size_t count)
{
    if (revision != 0 || mask != 3 || pin >= 65535 || count > 255 || (count && !package))
        return -1;
    int listed = 0;
    for (size_t i = 0; i < count; ++i) {
        if (package[i] > 65535)
            return -1;
        if (package[i] == pin)
            listed = 1;
    }
    return listed;
}
