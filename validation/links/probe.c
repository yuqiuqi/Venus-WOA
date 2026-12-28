/* Detached integration probe. No I/O. */
#include "../../integration/pclk.h"
#include "../coverage/coverage.h"
#include "../dfps/dfps.h"
#include "../display/extent.h"
#include "../gicc/extent.h"
#include "../ports/ports.h"
#include "../routes/audit.h"
#include "../status/events.h"
#include "../ucopy/diff.h"
#include "../vhf/life.h"

int main(void)
{
    const struct mode mode = {1440, 3200, 1440, 1, 18432000};
    const venus_span region = {0xe4d00000, 1048576};
    const venus_span copy = {0xe4d00000, 324};
    static const uint8_t table[324] = {[0]=2, [8]=8, [24]=1, [28]=7};
    static const uint32_t clocks[] = {1, 60, 6842, 181335, 226666666};
    if (venus_coverage(copy, &region, 1) != 2 ||
        venus_display_extent(&mode, 0xe2a00000, copy) != 4 ||
        venus_dfps_diff(table, sizeof table, 7) != 52 ||
        venus_pclk(clocks, 5) != 1)
        return 1;

    static uint8_t cpu[640];
    for (unsigned i = 0; i < 8; ++i) {
        cpu[i*80] = 11;
        cpu[i*80+1] = 80;
        cpu[i*80+8] = (uint8_t)i;
    }
    if (venus_gicc_trbe(cpu, sizeof cpu, 7) != -2)
        return 2;

    static const struct venus_route routes[] = {
        {1,0x81030000,0,1,48,0}, {1,0x81030001,0,2,48,0},
        {2,0x86030000,0,3,48,0}, {2,0x86030001,0,4,48,0}
    };
    const struct venus_stream stream = {2, 3, 0};
    if (venus_route_hits(routes, 4, &stream, 1) != 0x200)
        return 3;

    static const uint8_t zero[48] = {0}, reply[50] = {0,48}, status[9] = {64};
    static const uint8_t event[16] = {1,7}, window[32] = {2,2,[17]=7};
    if (venus_ucsi_diff(zero, 48, reply, 50, zero, 48) != 0 ||
        venus_status_events(0x80000900, status, 9) != 10 ||
        venus_port_diff(zero, 32, event, 16, window, 32, 160, 7) != 32)
        return 4;

    const uint16_t trace[] = {LIFE_START, LIFE_STARTED};
    return venus_life(trace, 2) == 0 ? 0 : 5;
}
