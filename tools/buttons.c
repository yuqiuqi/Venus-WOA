#include "buttons.h"

int venus_button_diff(const uint64_t *v, size_t count)
{
    if (!v || count != 26)
        return -1;
    if (v[0] != 0 || v[1] != 1 || v[2] != 0 || v[3] != 1 || v[4] != 13)
        return -1;

    const uint64_t *pins = v + 20;
    if (pins[0] == pins[2] || pins[0] == pins[4] || pins[2] == pins[4])
        return -1;

    unsigned used = 0, roles = 0;
    int diff = 0;
    for (unsigned i = 0; i < 3; ++i) {
        const uint64_t *r = v + 5 * (i + 1);
        if (r[0] != 1 || r[1] >= 3 || r[2] != v[1])
            return -1;
        unsigned index = (unsigned)r[1];
        unsigned bit = 1u << index;
        if (used & bit)
            return -1;
        used |= bit;

        unsigned role, expected;
        if (r[3] == 1 && r[4] == 129) {
            role = 1;
            expected = 7;
        } else if (r[3] == 12 && r[4] == 233) {
            role = 2;
            expected = 198;
        } else if (r[3] == 12 && r[4] == 234) {
            role = 4;
            expected = 6;
        } else {
            return -1;
        }
        if (roles & role)
            return -1;
        roles |= role;
        uint64_t pin = pins[2 * index], wake = pins[2 * index + 1];
        if (pin > 65535 || wake > 1)
            return -1;
        if (pin != expected || wake != (role == 1))
            diff |= (int)role;
    }
    return diff;
}
