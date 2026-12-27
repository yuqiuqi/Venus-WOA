#include <stdint.h>

static int valid_index(uint32_t limit, uint32_t flags, uint32_t index)
{
    return (flags & 2u) ? index != 0 && index <= limit : index == 0;
}

/* Compare two successful synthetic status observations of one store.
 * completed is a local evidence mask (delete=1, read-new=2).
 * indicated records a matching unsolicited status for the transition. */
int venus_sms_conflicts(uint32_t limit, uint32_t before, uint32_t previous,
                        uint32_t after, uint32_t current, uint32_t completed,
                        uint32_t indicated)
{
    if (!limit || (before | after | completed) > 3u || indicated > 1u)
        return -1;
    if (!valid_index(limit, before, previous) ||
        !valid_index(limit, after, current))
        return -1;

    uint32_t dropped = before & ~after;
    uint32_t raised = after & ~before;
    int missing = (int)(dropped & ~completed);
    return missing | ((raised && !indicated) ? 4 : 0);
}
