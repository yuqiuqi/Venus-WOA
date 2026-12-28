/* Offline single-type comparison. No platform calls, addresses or storage.
 * Mode 0: probe reports buffer too small. 1: missing. 2: other error.
 * Mode 3: default settings, no probe. 4: recovery, no calculation.
 * Bits 32..36: calculated, changed, request, probe error (mode 2), skipped.
 * Low 32 bits: projected pages when calculated. Zero rejects the input.
 */
unsigned long long venus_page_effect(unsigned old, unsigned used,
                                     unsigned floor, unsigned mode)
{
    const unsigned limit = 1u << 24;
    if (mode > 4 || old > limit || used > limit || floor > limit) return 0;
    if (mode == 4) return 1ULL << 36;

    unsigned next = old;
    if (used > old || (mode == 3 && old > used + used / 2))
        next = used + used / 4;
    if (next && next < 4) next = 4;
    if (next < floor) next = floor;

    unsigned changed = next != old;
    unsigned flags = 1u | (changed << 1);
    if (mode || changed) flags |= 4u;
    if (mode == 2) flags |= 8u;
    return ((unsigned long long)flags << 32) | next;
}
