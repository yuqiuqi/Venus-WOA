#include <stdint.h>
#include <stddef.h>

/* Detached, complete interval starting with a known present battery.
 * Each event is followed by its observed query tag. The caller supplies
 * count readable, aligned words. No hardware access or state changes. */
int venus_tag_history(uint32_t initial, uint32_t request,
                      const uint32_t *words, size_t count)
{
    if (!initial || !words || !count || count > 8 || (count & 1u))
        return -1;

    uint32_t last = initial;
    int present = 1;
    for (size_t i = 0; i < count; i += 2) {
        uint32_t op = words[i], tag = words[i+1];
        if (op == 1) {
            if (!present)
                return -1;
            present = 0;
        } else if (op == 2) {
            if (present || last == UINT32_MAX)
                return -1;
            ++last;
            present = 1;
        } else if (op == 3) {
            return !tag && i + 2 == count ? 3 : -1;
        } else if (op != 0) {
            return -1;
        }
        if (tag != (present ? last : 0))
            return -1;
    }
    if (present == 0)
        return 2;
    return last == request ? 0 : 1;
}
