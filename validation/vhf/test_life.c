/* Exercise real project helpers with synthetic calls only. */
#include "life.h"
#include "model.h"
#include "../../integration/queue.h"

static const unsigned valid[] = {
#include "ranks.inc"
};
static const struct {
    int result;
    unsigned length;
    uint16_t events[16];
} cases[] = {
#include "traces.inc"
};

NTSTATUS mock_finish(VHFOPERATIONHANDLE token, NTSTATUS status)
{
    unsigned *count = token;
    ++*count;
    return status;
}

/* Replay just the valid ten-event permutations. Feature entry marks
 * dispatch, with immediate handling at the completion position. */
static struct venus_queue queues[60];
static int replay(const uint16_t *steps, unsigned index)
{
    struct venus_queue *q = queues + index;
    const uint8_t down[9] = {0, 0x13, 1, 5, 32};
    struct venus_read h = {down, 9, 1}, t = {0};
    uint8_t bytes[2] = {0};
    HID_XFER_PACKET packet = {bytes, 2, 2};
    unsigned calls = 0;
    for (unsigned i = 0; i < 10; ++i) {
        switch (steps[i]) {
        case 3:
            if (venus_ready(&q->d)) return 1;
            break;
        case 260:
            if (venus_enqueue(q, h, t, 1) || venus_next(q) ||
                q->d.serial != 1 || q->d.packet[0] != 1 ||
                q->d.packet[1] != 1 || q->d.packet[61] != 1) return 1;
            break;
        case 261:
            if (venus_return(&q->d, 1, 0)) return 1;
            break;
        case 263:
            if (venus_get_feature(&calls, &packet) || calls != 1 ||
                bytes[0] != 2 || bytes[1] != 10) return 1;
            break;
        case 9:
            if (calls != 1 || q->d.phase != VENUS_WAIT ||
                q->d.accepted.tip != 1 || venus_gap(&q->d) != -1) return 1;
            break;
        }
    }
    return q->d.phase != VENUS_STOP;
}

static unsigned rank, accepted;
static uint16_t order[10];
static int permute(unsigned n, unsigned used)
{
    const uint16_t labels[10] = {1,2,3,260,261,262,263,8,9,10};
    if (n == 10) {
        int expected = accepted < 60 && rank == valid[accepted];
        ++rank;
        if (venus_life(order, 10) != (expected ? 1 : -1)) return 1;
        if (expected && replay(order, accepted++)) return 1;
        return 0;
    }
    for (unsigned i = 0; i < 10; ++i) {
        if (used & (1u << i)) continue;
        order[n] = labels[i];
        if (permute(n+1, used | (1u << i))) return 1;
    }
    return 0;
}

int main(void)
{
    uint16_t longest[65];
    longest[0] = 1;
    for (unsigned i = 1; i < 65; ++i)
        longest[i] = (uint16_t)(((i+1)/2)*256 + (i%2 ? 6 : 7));
    if (venus_life(NULL, 1) != -1 || venus_life(longest, 0) != -1 ||
        venus_life(longest, 64) != 0 || venus_life(longest, 65) != -1 ||
        venus_life(longest, SIZE_MAX) != -1) return 1;
    for (unsigned i = 0; i < sizeof cases / sizeof cases[0]; ++i)
        if (venus_life(cases[i].events, cases[i].length) != cases[i].result)
            return 2;
    if (permute(0, 0) || accepted != 60 || rank != 3628800) return 3;
    return 0;
}
