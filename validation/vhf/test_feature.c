/* Detached callback tests. No framework or device. */
#include "model.h"

static unsigned missing_token;

struct probe {
    HID_XFER_PACKET *packet;
    uint8_t *storage;
    unsigned expected, calls, bad, nested, seed;
    NTSTATUS result;
    HID_XFER_PACKET original;
};

static int scenario(unsigned id, uint32_t size, unsigned absent,
                    unsigned seed, NTSTATUS result, unsigned nested);

NTSTATUS mock_finish(VHFOPERATIONHANDLE token, NTSTATUS status)
{
    struct probe *p = token;
    if (!p) {
        ++missing_token;
        return -1;
    }
    if (++p->calls != 1)
        return -1;
    if (p->packet && (p->packet->reportId != p->original.reportId ||
                      p->packet->reportBuffer != p->original.reportBuffer ||
                      p->packet->reportBufferLen != p->original.reportBufferLen))
        p->bad = 1;
    if ((uint32_t)status != p->expected)
        p->bad = 1;
    if (p->storage[1] != (p->expected ? p->seed : 2) ||
        p->storage[2] != (p->expected ? 99 : 10))
        p->bad = 1;
    p->storage[1] = 0xaa;
    p->storage[2] = 0xbb;
    if (p->nested && scenario(2, 2, 0, 0xff, -17, 0))
        p->bad = 1;
    /* Model invalidation of metadata before returning to the caller. */
    if (p->packet) {
        p->packet->reportId = 0;
        p->packet->reportBuffer = NULL;
        p->packet->reportBufferLen = 0;
    }
    return p->result;
}

static int scenario(unsigned id, uint32_t size, unsigned absent,
                    unsigned seed, NTSTATUS result, unsigned nested)
{
    uint8_t storage[4] = {55, (uint8_t)seed, 99, 66};
    HID_XFER_PACKET packet = {absent == 1 ? NULL : storage+1, size, (uint8_t)id};
    unsigned expected = 0xc000000du;
    if (!absent && size == 2)
        expected = id == 2 ? 0 : 0xc00000bbu;
    struct probe p = {absent == 2 ? NULL : &packet, storage, expected, 0, 0, nested, seed, result, packet};
    NTSTATUS rc = venus_get_feature(&p, p.packet);
    if (p.calls != 1 || p.bad || rc != result)
        return 1;
    if (storage[0] != 55 || storage[3] != 66 ||
        storage[1] != 0xaa || storage[2] != 0xbb)
        return 2;
    return 0;
}

int main(void)
{
    const uint32_t lengths[] = {0, 1, 2, 3, 62, 258, UINT32_MAX};
    const NTSTATUS results[] = {0, 0x103, 0x40000000, INT32_MIN, -1};
    uint8_t untouched[2] = {17, 19};
    HID_XFER_PACKET valid = {untouched, 2, 2};
    if ((uint32_t)venus_get_feature(NULL, NULL) != 0xc000000du ||
        (uint32_t)venus_get_feature(NULL, &valid) != 0xc000000du || missing_token ||
        untouched[0] != 17 || untouched[1] != 19 || valid.reportBuffer != untouched ||
        valid.reportId != 2 || valid.reportBufferLen != 2)
        return 3;
    for (unsigned id = 0; id < 256; ++id)
        for (unsigned n = 0; n < sizeof lengths / sizeof lengths[0]; ++n)
            for (unsigned absent = 0; absent < 3; ++absent)
                for (unsigned k = 0; k < sizeof results / sizeof results[0]; ++k)
                    for (unsigned seed = 0; seed <= 255; seed += 51)
                        if (scenario(id, lengths[n], absent, seed, results[k], 0))
                            return 4;
    for (unsigned seed = 0; seed < 256; ++seed)
        if (scenario(2, 2, 0, seed, 0, 1))
            return 5;
    return 0;
}
