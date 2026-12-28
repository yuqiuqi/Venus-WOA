#include <stdint.h>
#include <stddef.h>

/* Detached, unmodified DXE expression body only. Caller supplies n readable
 * bytes. Zero means unsupported or invalid. Otherwise subtract one for a
 * truth mask (bit 0 protocol absent, bit 1 present). No dispatch decision. */
unsigned venus_logger_truth(const uint8_t *data, size_t n)
{
    static const uint8_t protocol[16] = {
        0x5c, 0x69, 0x4f, 0x43, 0x26, 0xef, 0x12, 0x4a,
        0x9e, 0xba, 0xdd, 0xef, 0x00, 0x97, 0x49, 0x7c
    };
    uint8_t stack[16];
    size_t depth = 0;
    if (!data || n > 128)
        return 0;
    for (size_t i = 0; i < n;) {
        unsigned op = data[i++];
        if (op == 8)
            return i == n && depth == 1 ? 1u + stack[0] : 0;
        if (op == 5) {
            if (!depth)
                return 0;
            stack[depth-1] ^= 3;
        } else if (op == 3 || op == 4) {
            if (depth < 2)
                return 0;
            unsigned right = stack[--depth];
            if (op == 3)
                stack[depth-1] &= right;
            else
                stack[depth-1] |= right;
        } else {
            if (depth == 16)
                return 0;
            if (op == 2) {
                if (n - i < 16)
                    return 0;
                for (size_t j = 0; j < 16; j++)
                    if (data[i++] != protocol[j])
                        return 0;
                stack[depth++] = 2;
            } else if (op == 6 || op == 7) {
                stack[depth++] = op == 6 ? 3 : 0;
            } else {
                return 0;
            }
        }
    }
    return 0;
}
