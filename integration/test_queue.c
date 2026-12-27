#include "queue.h"

typedef struct venus_queue Queue;
static Queue trials[512], bad[32], edge[13];
static uint8_t head[9], tail[249];

static void make(unsigned n, int repeated)
{
    head[0] = tail[0] = 0xee;
    for (unsigned i = 0; i < n; ++i) {
        uint8_t *e = i ? tail + 1 + (i-1)*8 : head + 1;
        e[0] = repeated && i ? (i == 31 ? 0x33 : 0x23) : 0x13;
        e[1] = (uint8_t)(1 + (repeated ? 0 : 16*i));
        e[2] = (uint8_t)(40 + i);
        e[3] = 0x70;
        e[7] = (uint8_t)(n-i-1);
    }
}

static int load(Queue *q, unsigned n, uint32_t cuts)
{
    struct venus_read h = {head, 9, 1}, t = {0};
    if (n > 1) {
        t.data = tail;
        t.size = 1 + (n-1)*8;
        t.status = 1;
    }
    return venus_enqueue(q, h, t, cuts);
}

static int stopped(Queue *q)
{
    return q->d.phase == VENUS_STOP && venus_next(q) == -1 && venus_ready(&q->d) == -1;
}

int main(void)
{
    if (load(NULL, 1, 1) != -1 || venus_next(NULL) != -1)
        return 1;
    for (unsigned cuts = 512; cuts < 1024; ++cuts) {
        Queue *q = trials + (cuts-512);
        make(10, 0);
        if (load(q, 10, cuts) != 0 || q->d.serial || q->d.accepted.tip)
            return 2;
        head[1] = tail[1] = 0;
        unsigned live = 0, serial = 0;
        for (unsigned i = 0; i < 10; ++i) {
            if (!(cuts & (1u << i)))
                continue;
            if (venus_ready(&q->d) || venus_next(q) || q->d.accepted.tip != live ||
                q->d.serial != ++serial || q->d.packet[61] != i+1)
                return 3;
            for (unsigned j = 0; j <= i; ++j) {
                uint8_t *p = q->d.packet + 1 + 6*j;
                if (p[0] != 1 || p[1] != j || p[2] != 40+j || p[3] || p[4] != 7 || p[5])
                    return 4;
            }
            live = (1u << (i+1))-1;
            if (venus_return(&q->d, serial, 0) || q->d.accepted.tip != live)
                return 5;
        }
        if (venus_ready(&q->d) || venus_next(q) != -1 || !stopped(q))
            return 6;
    }
    for (unsigned i = 0; i < 32; ++i) {
        make(32, 1);
        if (i)
            tail[1+(i-1)*8] = 0;
        else
            head[1] = 0;
        if (load(bad+i, 32, UINT32_MAX) != -1 || !stopped(bad+i) ||
            bad[i].d.serial || bad[i].d.accepted.tip)
            return 7;
    }
    make(32, 1);
    Queue *q = edge;
    if (venus_ready(&q->d) || load(q, 32, UINT32_MAX))
        return 8;
    for (unsigned i = 0; i < 32; ++i) {
        if (venus_next(q) || q->d.packet[3] != (i == 31 ? 70 : 40+i) ||
            q->d.packet[1] != (i != 31) || venus_ready(&q->d) ||
            venus_return(&q->d, i+1, 0))
            return 9;
    }
    if (load(edge+1, 32, UINT32_MAX-1) != -1 || !stopped(edge+1))
        return 10;
    make(1, 1);
    if (load(q, 1, 1) || venus_next(q) || venus_return(&q->d, 33, 0))
        return 11;
    head[1] = 0x23;
    if (load(q, 1, 1) || venus_ready(&q->d) || venus_next(q) ||
        venus_return(&q->d, 34, 1) != -1 || !stopped(q) || load(q, 1, 1) != -1)
        return 12;
    make(1, 0);
    if (load(edge+2, 1, 3) != -1 || load(edge+3, 1, 0) != -1 ||
        !stopped(edge+2) || !stopped(edge+3))
        return 13;
    q = edge+4;
    if (load(q, 1, 1) || load(q, 1, 1) != -1 || !stopped(q))
        return 14;
    for (unsigned early = 0; early < 2; ++early) {
        q = edge+5+early;
        if (load(q, 1, 1) || venus_ready(&q->d) || venus_next(q) ||
            (early && venus_ready(&q->d)))
            return 15;
        if (load(q, 1, 1) != -1 || !stopped(q) || q->d.packet[3] != 40)
            return 16;
    }
    head[8] = 1;
    if (load(edge+7, 1, 1) != -1 || !stopped(edge+7))
        return 17;
    make(2, 0);
    edge[8].d.serial = edge[9].d.serial = UINT32_MAX-1;
    if (load(edge+8, 2, 3) != -1 || !stopped(edge+8) || load(edge+9, 2, 2))
        return 18;
    if (load(edge+10, 2, 1) != -1 || !stopped(edge+10))
        return 19;
    if (load(edge+11, 2, 3) || venus_next(edge+11) != -1 || !stopped(edge+11))
        return 20;
    q = edge+12;
    make(1, 0);
    if (load(q, 1, 1) || venus_ready(&q->d) || venus_next(q) || venus_return(&q->d, 1, 0))
        return 21;
    uint8_t previous[62];
    for (unsigned i = 0; i < sizeof previous; ++i)
        previous[i] = q->d.packet[i];
    head[1] = 0x23;
    if (load(q, 1, 1) || q->d.phase != VENUS_WAIT)
        return 21;
    for (unsigned i = 0; i < sizeof previous; ++i)
        if (previous[i] != q->d.packet[i])
            return 22;
    if (venus_ready(&q->d) || venus_next(q) || venus_return(&q->d, 2, 0))
        return 21;
    head[8] = 1;
    if (load(q, 1, 1) != -1 || !stopped(q) || q->d.serial != 2)
        return 21;
    return 0;
}
