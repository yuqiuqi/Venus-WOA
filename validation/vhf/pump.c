#include "pump.h"

_Static_assert(sizeof(HID_XFER_PACKET) == 16, "packet");
_Static_assert(offsetof(HID_XFER_PACKET, reportBuffer) == 0, "buffer");
_Static_assert(offsetof(HID_XFER_PACKET, reportBufferLen) == 8, "length");
_Static_assert(offsetof(HID_XFER_PACKET, reportId) == 12, "id");

static int reserve(struct venus_pump *p)
{
    struct venus_queue *q = &p->queue;
    if (q->d.phase != VENUS_READY || q->cursor == q->count)
        return 0;
    if (venus_next(q))
        return -1;

    p->transfer.reportBuffer = q->d.packet;
    p->transfer.reportBufferLen = sizeof q->d.packet;
    p->transfer.reportId = q->d.packet[0];
    return 1;
}

int venus_pump_ready(struct venus_pump *p)
{
    if (!p || venus_ready(&p->queue.d))
        return -1;
    return reserve(p);
}

int venus_pump_load(struct venus_pump *p, struct venus_read head,
                    struct venus_read tail, uint32_t cuts)
{
    if (!p || venus_enqueue(&p->queue, head, tail, cuts))
        return -1;
    return reserve(p);
}

int venus_pump_result(struct venus_pump *p, uint32_t serial, uint32_t status)
{
    if (!p || venus_return(&p->queue.d, serial, status))
        return -1;
    return reserve(p);
}

int venus_pump_gap(struct venus_pump *p)
{
    return p ? venus_gap(&p->queue.d) : -1;
}
