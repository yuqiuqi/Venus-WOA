#include "pump.h"

typedef struct venus_pump Pump;
static Pump paths[46656], drains[33], malformed;

static int packet(const Pump *p, unsigned serial, unsigned x, unsigned tip)
{
    const HID_XFER_PACKET *r = &p->transfer;
    if (p->queue.d.serial != serial)
        return 0;
    if (!serial)
        return !r->reportBuffer && !r->reportBufferLen && !r->reportId;
    if (r->reportBuffer != p->queue.d.packet || r->reportBufferLen != 62 || r->reportId != 1)
        return 0;
    for (unsigned i = 0; i < 62; ++i) {
        unsigned expected = i == 0 || i == 61 ? 1 : i == 1 ? tip : i == 3 ? x : i == 5 ? 7 : 0;
        if (r->reportBuffer[i] != expected)
            return 0;
    }
    return 1;
}

/* Six events, all six-step words. One enter then motions. */
static int trace(Pump *p, unsigned word)
{
    unsigned credit = 0, pending = 0, busy = 0, stop = 0;
    unsigned allocated = 0, accepted = 0;
    for (unsigned i = 0; i < 6; ++i, word /= 6) {
        unsigned action = word % 6;
        int rc;
        if (action == 0) {
            rc = venus_pump_ready(p);
            if (credit)
                stop = 1;
            credit = 1;
        } else if (action == 1) {
            uint8_t h[] = {0, accepted ? 0x23 : 0x13, 1, (uint8_t)(41+accepted), 0x70,0,0,0,0};
            rc = venus_pump_load(p, (struct venus_read){h,9,1}, (struct venus_read){0}, 1);
            if (pending || busy)
                stop = 1;
            pending = 1;
        } else if (action == 5) {
            rc = venus_pump_gap(p);
            stop = 1;
        } else {
            rc = venus_pump_result(p, action == 4 ? allocated-1 : allocated,
                                   action == 3 ? 0x103 : 0);
            if (!busy || action != 2)
                stop = 1;
            if (!stop)
                ++accepted;
            busy = 0;
        }
        int expected = stop ? -1 : 0;
        if (!stop && pending && credit && !busy) {
            ++allocated;
            expected = 1;
            busy = 1;
            credit = pending = 0;
        }
        if (rc != expected || (p->queue.d.phase == VENUS_STOP) != (int)stop)
            return 2;
        if (!packet(p, allocated, 40+allocated, 1))
            return 3;
        if (p->queue.d.accepted.tip != !!accepted ||
            p->queue.d.accepted.xy[0] != (accepted ? ((40+accepted)<<16)+7 : 0))
            return 4;
    }
    return 0;
}

static int retained(const Pump *p, unsigned i)
{
    const struct venus_contacts *c = &p->queue.d.accepted;
    return p->queue.d.phase == VENUS_STOP && c->tip == (i != 1) &&
           c->reported == c->tip && c->xy[0] == (i == 1 ? 0 : ((39+i)<<16)+7) &&
           packet(p, i, i == 32 ? 71 : 40+i, i != 32);
}

int main(void)
{
    struct venus_read empty = {0};
    if (venus_pump_ready(NULL) != -1 || venus_pump_gap(NULL) != -1 ||
        venus_pump_load(NULL, empty, empty, 1) != -1 || venus_pump_result(NULL, 1, 0) != -1)
        return 1;
    for (unsigned i = 0; i < 46656; ++i) {
        int code = trace(paths + i, i);
        if (code)
            return code;
    }
    uint8_t h[] = {0,0x13,1,41,0x70,0,0,0,31};
    uint8_t t[249];
    t[0] = 0;
    for (unsigned i = 1; i < 32; ++i) {
        uint8_t *e = t+1+(i-1)*8;
        for (unsigned j = 0; j < 8; ++j)
            e[j] = h[j+1];
        e[0] = i == 31 ? 0x33 : 0x23;
        e[2] = (uint8_t)(41+i);
        e[7] = (uint8_t)(31-i);
    }
    struct venus_read first = {h,9,1}, rest = {t,249,1};
    for (unsigned fault = 0; fault <= 32; ++fault) {
        Pump *p = drains+fault;
        if (venus_pump_ready(p) || venus_pump_load(p, first, rest, UINT32_MAX) != 1)
            return 5;
        for (unsigned i = 1; i <= 32; ++i) {
            unsigned x = i == 32 ? 71 : 40+i;
            if (!packet(p, i, x, i != 32) || venus_pump_ready(p) || !packet(p, i, x, i != 32))
                return 6;
            if (i == fault) {
                if (venus_pump_result(p, i, i & 1u ? 0xc0000001u : 0x80000000u) != -1 ||
                    !retained(p, i) || venus_pump_result(p, i, 0) != -1 || !retained(p, i))
                    return 7;
                break;
            }
            if (venus_pump_result(p, i, 0) != (i < 32))
                return 8;
        }
        if (!fault && (p->queue.d.accepted.tip || p->queue.d.phase != VENUS_READY))
            return 9;
    }
    static Pump late;
    h[8] = 1;
    t[8] = 0;
    if (venus_pump_load(&late, first, (struct venus_read){t,9,1}, 3) != 0 ||
        venus_pump_ready(&late) != 1 || !packet(&late, 1, 41, 1) ||
        venus_pump_result(&late, 1, 0) != 0 || !packet(&late, 1, 41, 1) ||
        late.queue.d.accepted.xy[0] != (41u<<16)+7 ||
        venus_pump_ready(&late) != 1 || !packet(&late, 2, 42, 1) ||
        venus_pump_result(&late, 2, 0) != 0 || late.queue.d.phase != VENUS_WAIT ||
        late.queue.d.accepted.xy[0] != (42u<<16)+7)
        return 11;
    h[8] = 31;
    t[8] = 30;
    t[241] = 0;
    if (venus_pump_ready(&malformed) || venus_pump_load(&malformed, first, rest, UINT32_MAX) != -1 ||
        !packet(&malformed, 0, 0, 0) || venus_pump_ready(&malformed) != -1)
        return 10;
    return 0;
}
