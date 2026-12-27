#include <stddef.h>
#include <stdint.h>

/* Compare the two pinned zone declarations only. The caller supplies length
 * readable bytes without a terminator and both complete 32-bit observations.
 * A matching label conveys no permission to bind a device or change policy. */
int venus_zone_pair(const char *board, size_t length, uint32_t subtype,
                    uint32_t sta59, uint32_t sta38)
{
    if (!board || length != 8)
        return -1;
    int mtp = 1, qrd = 1;
    for (size_t i = 0; i < 8; ++i) {
        mtp &= board[i] == "MTP08350"[i];
        qrd &= board[i] == "QRD08350"[i];
    }
    if (!mtp && !qrd)
        return -1;

    int exclusive = qrd && subtype == 4;
    int shared = qrd && subtype == 2;
    if (sta59 != (exclusive || shared ? 15u : 0u) ||
        sta38 != (exclusive ? 0u : 15u))
        return -1;
    if (shared)
        return -2;
    return exclusive ? 59 : 38;
}
