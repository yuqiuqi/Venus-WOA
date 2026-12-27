/* Offline comparisons. No firmware data structures are constructed or modified. */
#include <stdint.h>

int venus_handoff_paths(unsigned option, unsigned system, unsigned runtime, unsigned used)
{
    if (option > 4 || system > 1 || runtime > 1 || used >= 128)
        return -1;
    int paths = option == 3 ? 0 : 4;
    if (paths && used == 127)
        return -1;
    if (option && option != 4)
        paths |= 1;
    if (option && (system || runtime))
        paths |= 2;
    return paths;
}

/* Require representable exclusive ends, including the entry stack pointer. */
static int valid(uint64_t base, uint64_t size)
{
    return size && size <= UINT64_MAX - base;
}

int venus_stack_evidence(uint64_t heap, uint64_t bytes, uint64_t named, uint64_t size,
                         uint64_t entry, uint64_t length)
{
    if (!valid(heap, bytes) || !valid(named, size) || !valid(entry, length) || size > bytes)
        return -1;
    const uint64_t derived = heap + bytes - size;
    int matches = named == derived ? 2 : 0;
    if (length == size) {
        if (entry == named)
            matches |= 1;
        if (entry == derived)
            matches |= 4;
    }
    return matches;
}
