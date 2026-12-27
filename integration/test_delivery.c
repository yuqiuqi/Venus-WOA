#include "delivery.h"

static const struct {
    char trace[11];
    unsigned phase, serial, live, staged, x;
} rows[] = {
#include "histories.inc"
};

static int step(struct venus_delivery *d, char op)
{
    const uint8_t down[8] = {0x13, 1, 5};
    const uint8_t move[8] = {0x23, 1, 9};
    const uint8_t up[8] = {0x33, 1};
    switch (op) {
    case 'R': return venus_ready(d);
    case 'D': return venus_stage(d, down, 8);
    case 'M': return venus_stage(d, move, 8);
    case 'U': return venus_stage(d, up, 8);
    case 'S': return venus_return(d, d->serial, 0);
    case 'F': return venus_return(d, d->serial, 0xc0000001u);
    case 'P': return venus_return(d, d->serial, 0x103u);
    case 'T': return venus_return(d, d->serial - 1u, 0);
    case 'N': return venus_return(d, d->serial + 1u, 0);
    case 'I': return venus_return(d, d->serial, 1);
    case 'L': return venus_stage(d, NULL, 8);
    case 'B': return venus_stage(d, down, SIZE_MAX);
    case 'G': return venus_gap(d);
    default: return venus_stage(d, down, 7);
    }
}

int main(void)
{
    for (unsigned i = 0; i < sizeof rows / sizeof rows[0]; ++i) {
        struct venus_delivery d = {0};
        int rc = 0;
        for (unsigned j = 0; rows[i].trace[j]; ++j)
            rc = step(&d, rows[i].trace[j]);
        if (rc != (rows[i].phase == 4 ? -1 : 0))
            return 2;
        if (d.phase != rows[i].phase || d.serial != rows[i].serial)
            return 3;
        if (d.accepted.tip != !!rows[i].live || d.candidate.tip != !!rows[i].staged ||
            (rows[i].live && d.accepted.xy[0] != rows[i].live << 16) ||
            (rows[i].staged && d.candidate.xy[0] != rows[i].staged << 16))
            return 4;
        for (unsigned j = 0; j < 62; ++j) {
            unsigned value = 0;
            if (j == 0 || j == 61)
                value = !!rows[i].serial;
            if (j == 1)
                value = !!rows[i].staged;
            if (j == 3)
                value = rows[i].x;
            if (d.packet[j] != value)
                return 5;
        }
        if (d.phase == 4 && (step(&d, 'R') != -1 || step(&d, 'D') != -1 ||
            step(&d, 'S') != -1 || d.phase != 4))
            return 6;
    }
    struct venus_delivery max = {0};
    max.serial = UINT32_MAX-1u;
    if (step(&max, 'R') || step(&max, 'D') || max.serial != UINT32_MAX ||
        step(&max, 'S') || max.accepted.tip != 1)
        return 12;
    if (step(&max, 'R') || step(&max, 'M') != -1 ||
        max.phase != 4 || max.serial != UINT32_MAX || max.packet[3] != 5 || max.accepted.xy[0] != 0x50000)
        return 7;
    if (venus_ready(NULL) != -1 || venus_stage(NULL, NULL, 0) != -1 ||
        venus_return(NULL, 0, 0) != -1 || venus_gap(NULL) != -1)
        return 8;
    /* A failed lift must preserve both the accepted two-contact state
     * and the staged packet, including its last release coordinates. */
    struct venus_delivery pair = {0};
    const uint8_t both[16] = {0x13, 1, 5, 32, 0, 0, 0, 0, 0x13, 0x91, 6, 48};
    if (venus_ready(&pair) || venus_stage(&pair, both, 16) || pair.accepted.tip ||
        venus_return(&pair, 1, 0) || venus_ready(&pair) || step(&pair, 'U') ||
        pair.accepted.tip != 513 || pair.candidate.tip != 512 ||
        pair.candidate.reported != 513 || pair.candidate.xy[0] != 0x50002 ||
        pair.candidate.xy[9] != 0x60003 || pair.packet[1] || pair.packet[3] != 5 ||
        pair.packet[5] != 2 || pair.packet[8] != 9 || pair.packet[61] != 2)
        return 9;
    uint8_t held[62];
    for (unsigned i = 0; i < 62; ++i)
        held[i] = pair.packet[i];
    if (venus_ready(&pair) || venus_return(&pair, 2, 0x103) != -1 ||
        pair.phase != VENUS_STOP || pair.accepted.tip != 513 ||
        pair.accepted.reported != 513 || pair.accepted.xy[0] != 0x50002 ||
        pair.accepted.xy[9] != 0x60003 || step(&pair, 'D') != -1)
        return 10;
    for (unsigned i = 0; i < 62; ++i)
        if (held[i] != pair.packet[i])
            return 11;
    return 0;
}
