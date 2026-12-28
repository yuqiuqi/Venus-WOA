#include "geometry.h"

static uint32_t le32(const uint8_t *p)
{
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 |
           (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

static uint64_t le64(const uint8_t *p)
{
    return le32(p) | (uint64_t)le32(p+4) << 32;
}

static int complete(struct venus_response r, size_t n, uint64_t ticket)
{
    return r.data && !r.status && r.length == n && r.ticket == ticket;
}

int venus_geometry_consistent(const struct venus_extent *m,
                              struct venus_response capacity,
                              struct venus_response alignment,
                              struct venus_response unit)
{
    if (!m || !m->ticket || m->present != 1 || m->partition ||
        (m->revision != 0x20001 && m->revision != 0x2001f) ||
        !complete(capacity, 32, m->ticket) || !complete(alignment, 28, m->ticket) ||
        !complete(unit, 9, m->ticket))
        return 0;
    const uint8_t *c = capacity.data, *a = alignment.data;
    if (le32(c) != 32 || le32(c+4) != 32 || le32(a) != 28 || le32(a+4) != 28)
        return 0;

    uint32_t block = m->block;
    if ((block != 512 && block != 4096) || le32(c+8) != block ||
        le32(a+16) != block || unit.data[0] != (block == 512 ? 9 : 12))
        return 0;

    uint64_t count = le64(c+16);
    uint64_t bytes = le64(c+24);
    uint64_t lu = 0;
    for (unsigned i = 1; i <= 8; ++i)
        lu = (lu << 8) | unit.data[i];
    if (!count || count > (uint64_t)INT64_MAX / block || bytes != count * block ||
        lu != count || m->last != count - 1)
        return 0;

    /* Local profile limits also bound every 32-bit product below. */
    uint32_t ratio = m->ratio;
    if (!ratio || ratio > 8 || (ratio & (ratio-1)) ||
        m->first_aligned >= ratio || m->first_aligned > m->last ||
        le32(a+20) != ratio * block)
        return 0;
    uint32_t before = m->first_aligned ? ratio - (uint32_t)m->first_aligned : 0;
    return le32(a+24) == before * block;
}
