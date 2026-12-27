#include "fifo.h"
#include "touch_packet.h"

typedef struct venus_read span;
static uint8_t first[10], rest[250], expected[256], guarded[258];

static int trial(span a, span b, size_t capacity, int result)
{
    for (unsigned i = 0; i < sizeof guarded; ++i)
        guarded[i] = 0xa5;
    int got = venus_fifo(a, b, guarded + 1, capacity);
    if (got != result)
        return 2;
    for (int i = 0; i < 258; ++i) {
        uint8_t value = i > 0 && i <= result ? expected[i-1] : 0xa5;
        if (guarded[i] != value)
            return 3;
    }
    return 0;
}

#define CHECK(a,b,n,r) do { int rc = trial(a,b,n,r); if (rc) return rc; } while (0)

int main(void)
{
    span none = {NULL, 0, 0};
    for (unsigned count = 1; count <= 32; ++count) {
        unsigned bytes = 8 * count;
        for (unsigned high = 0; high < 8; ++high) {
            for (unsigned i = 0; i < bytes; ++i)
                expected[i] = (uint8_t)(i * 73 + count * 17 + high);
            expected[7] = (uint8_t)(32 * high + count - 1);
            first[0] = (uint8_t)(count + high);
            rest[0] = (uint8_t)(255 - first[0]);
            for (unsigned i = 0; i < 8; ++i)
                first[i+1] = expected[i];
            for (unsigned i = 8; i < bytes; ++i)
                rest[i-7] = expected[i];
            span a = {first, 9, 1};
            span b = {rest, bytes-7, 1};
            if (count == 1)
                b = none;
            if (venus_fifo(a, b, NULL, bytes) != -1)
                return 1;
            CHECK(a,b,bytes,(int)bytes);
            CHECK(a,b,bytes-1,-1);
            CHECK(a,b,bytes+1,-1);
            CHECK(a,b,SIZE_MAX,-1);
            span bad = a;
            bad.data = NULL;
            CHECK(bad,b,bytes,-1);
            for (int status = -1; status <= 2; ++status) {
                bad = a;
                bad.status = status;
                if (status != 1)
                    CHECK(bad,b,bytes,-1);
                bad = b;
                bad.status = status;
                if (status != b.status)
                    CHECK(a,bad,bytes,-1);
            }
            bad = b;
            bad.data = count == 1 ? rest : NULL;
            CHECK(a,bad,bytes,-1);
            if (count > 1)
                CHECK(a,none,bytes,-1);
            bad = a;
            bad.size = SIZE_MAX;
            CHECK(bad,b,bytes,-1);
            bad = b;
            bad.size = SIZE_MAX;
            CHECK(a,bad,bytes,-1);
            for (size_t n = 0; n <= 10; ++n) {
                if (n == 9)
                    continue;
                bad = a;
                bad.size = n;
                CHECK(bad,b,bytes,-1);
            }
            for (size_t n = 0; n <= 250; ++n) {
                if (n == b.size)
                    continue;
                bad = b;
                bad.size = n;
                CHECK(a,bad,bytes,-1);
            }
        }
    }

    /* Independently vary the first count byte while keeping the captured
     * sizes and output fixed. No changed count may validate. */
    for (unsigned n = 1; n <= 32; ++n) {
        span a = {first, 9, 1}, b = {rest, 1 + (n-1)*8, 1};
        if (n == 1)
            b = none;
        for (unsigned other = 1; other <= 32; ++other) {
            if (other == n)
                continue;
            first[8] = (uint8_t)(other - 1);
            CHECK(a,b,8*n,-1);
        }
    }

    /* Only this fixture has an independently known frame boundary. */
    const uint8_t left[] = {0xee, 0x13, 1, 5, 32, 0, 0, 0, 1};
    const uint8_t right[] = {0xaa, 0x13, 0x91, 6, 48, 0, 0, 0, 0};
    span a = {left, sizeof left, 1}, b = {right, sizeof right, 1};
    struct venus_contacts state = {0};
    uint8_t packet[62];
    if (venus_fifo(a, b, guarded, 16) != 16 ||
        venus_touch_packet(&state, guarded, 16, packet, 62) != 62 ||
        state.tip != 513 || packet[61] != 2 || packet[2] || packet[8] != 9 ||
        packet[3] != 5 || packet[5] != 2 || packet[9] != 6 || packet[11] != 3)
        return 4;
    return 0;
}
