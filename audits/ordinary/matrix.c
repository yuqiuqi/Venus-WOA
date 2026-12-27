/* Independent observation oracle for the ordinary path only. */
#include <stdint.h>
#include <stddef.h>

int venus_ordinary_observation(const uint32_t *v, size_t count);

static int check_row(uint32_t ui, uint32_t cap, uint32_t flags)
{
    uint32_t v[8] = {ui, cap, flags, 0, 0, 0, 0, 0};
    uint32_t event = (flags & 7) ? 0 : (ui < cap ? ui : cap);
    uint32_t argument = event;
    if (event == 1 || event == 2 || event == 3)
        argument = 4;
    if (flags & 8) {
        v[3] = 1;
        v[4] = argument;
    } else if ((flags & 48) == 0) {
        v[3] = event ? 14 : 12;
        v[5] = event;
        v[6] = event;
        v[7] = argument;
    }
    if (venus_ordinary_observation(v, 8) != 1)
        return 1;
    for (size_t k = 3; k < 8; ++k) {
        v[k] ^= 1;
        if (venus_ordinary_observation(v, 8) != 0)
            return 1;
        v[k] ^= 1;
    }
    return 0;
}

int main(void)
{
    uint32_t v[8] = {0};
    if (venus_ordinary_observation(NULL, 8) != -1)
        return 1;
    for (size_t i = 0; i < 10; ++i)
        if (i != 8 && venus_ordinary_observation(v, i) != -1)
            return 2;
    if (venus_ordinary_observation(v, SIZE_MAX) != -1)
        return 2;
    for (uint32_t flags = 0; flags < 64; ++flags)
        for (uint32_t ui = 0; ui <= 7; ++ui)
            for (uint32_t cap = 0; cap <= 7; ++cap)
                if (check_row(ui, cap, flags))
                    return 3;

    /* Valid full-brightness record. Change one input or observation at a time. */
    uint32_t full[8] = {2047, 2047, 0, 14, 0, 2047, 2047, 2047};
    for (size_t i = 0; i < 8; ++i) {
        uint32_t old = full[i];
        full[i] = i == 2 ? 64 : 2048;
        if (venus_ordinary_observation(full, 8) != 0)
            return 4;
        full[i] = UINT32_MAX;
        if (venus_ordinary_observation(full, 8) != 0)
            return 4;
        full[i] = old;
    }
    uint32_t different = 0, above = 0;
    for (uint32_t ui = 0; ui <= 2047; ++ui) {
        for (uint32_t cap = 0; cap <= 2047; ++cap) {
            uint32_t e = ui < cap ? ui : cap;
            uint32_t row[8] = {ui, cap, 0, e ? 14 : 12, 0, e, e, e};
            /* Probe two claims. Equal payloads and a callback no higher than cap. */
            int same = venus_ordinary_observation(row, 8);
            int mismatch = ui && cap && (ui <= 3 || cap <= 3);
            if (same != !mismatch)
                return 5;
            if (!same) {
                ++different;
                row[7] = 4;
                if (venus_ordinary_observation(row, 8) != 1)
                    return 5;
            }
            above += row[7] > cap;
        }
    }
    return different == 12273 && above == 6141 ? 0 : 6;
}
