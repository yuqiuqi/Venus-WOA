/* Detached comparison only. The caller verifies transport, source,
 * platform identity, freshness and a single capture epoch independently.
 * No sensor access, firmware evaluation or thermal policy is implemented. */
#include <stdint.h>
#include <stddef.h>

int venus_zone_pair(const char *, size_t, uint32_t, uint32_t, uint32_t);

static uint32_t le(const uint8_t *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static int tag(const uint8_t *p, const char *s)
{
    return p[0] == s[0] && p[1] == s[1] && p[2] == s[2] && p[3] == s[3];
}

/* Each 44-byte record includes zone, method, epoch, status, Information
 * and one detached V1 integer response. Negative results reject evidence.
 * Only differences from initial declarations are returned as a bit set. */
int venus_zone_snapshot(const char *board, size_t length, uint32_t subtype,
                        uint32_t sta59, uint32_t sta38, const uint8_t *p,
                        size_t n, uint32_t epoch)
{
    static const char methods[5][5] = {"_PSV","_CRT","_TC1","_TC2","_TSP"};
    static const uint32_t initial[2][5] = {
        {0x0e60,0x0f28,0,0x14,0x32}, {0x0e60,0x0f5a,1,2,0x0a}
    };
    if (!p || n != 220 || !epoch)
        return -1;
    int zone = venus_zone_pair(board, length, subtype, sta59, sta38);
    if (zone < 0)
        return zone;
    unsigned seen = 0;
    int diff = 0;
    for (unsigned i=0; i<5; ++i, p+=44) {
        if (!tag(p, zone == 59 ? "TZ59" : "TZ38") || le(p+8) != epoch ||
            le(p+12) || le(p+16) != 20 || le(p+20))
            return -1;
        if (!tag(p+24, "AeoB") || le(p+28) != 20 || le(p+32) != 1 ||
            le(p+36) != 0x00040000)
            return -1;
        unsigned j = 0;
        while (j<5 && !tag(p+4, methods[j]))
            ++j;
        if (j == 5 || (seen & (1u << j)))
            return -1;
        seen |= 1u << j;
        if (le(p+40) != initial[zone == 59][j])
            diff |= 1 << j;
    }
    return diff;
}
