#include "queue.h"

int venus_enqueue(struct venus_queue *q, struct venus_read head,
                  struct venus_read tail, uint32_t cuts)
{
    if (!q)
        return -1;
    struct venus_delivery *d = &q->d;
    if ((d->phase != VENUS_READY && d->phase != VENUS_WAIT) ||
        q->cursor != q->count || !cuts)
        return venus_gap(d);

    /* Derive the required payload size from the last supplied boundary.
     * The FIFO decoder independently checks the receive count and spans. */
    unsigned length = 0;
    for (uint32_t mask = cuts; mask; mask >>= 1)
        length += 8;
    if (venus_fifo(head, tail, q->events, length) != (int)length)
        return venus_gap(d);

    struct venus_contacts trial = d->accepted;
    unsigned start = 0, count = 0;
    for (unsigned i = 0; i < length / 8; ++i) {
        if (!(cuts & (UINT32_C(1) << i)))
            continue;
        unsigned end = (i + 1) * 8;
        if (venus_contact_frame(&trial, q->events + start, end - start, &trial) < 1)
            return venus_gap(d);
        q->end[count++] = (uint16_t)end;
        start = end;
    }
    if (count > UINT32_MAX - d->serial)
        return venus_gap(d);
    q->count = count;
    q->cursor = 0;
    return 0;
}

int venus_next(struct venus_queue *q)
{
    if (!q)
        return -1;
    unsigned i = q->cursor;
    if (i >= q->count)
        return venus_gap(&q->d);
    unsigned start = i ? q->end[i-1] : 0;
    if (venus_stage(&q->d, q->events + start, q->end[i] - start))
        return -1;
    ++q->cursor;
    return 0;
}
