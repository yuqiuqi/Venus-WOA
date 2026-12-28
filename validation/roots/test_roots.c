#include "roots.h"
#include "cases.inc"

int main(void)
{
    struct venus_root rows[7];
    for (unsigned i = 0; i < 7; ++i)
        rows[i] = (struct venus_root){i, UINT32_MAX, 0, 0};
    if (venus_root_view(NULL,7) != -1 || venus_root_view(rows,6) != -1 ||
        venus_root_view(rows,8) != -1 || venus_root_view(rows,SIZE_MAX) != -1 ||
        venus_root_view(rows,7) != 0x7f0001)
        return 1;
    rows[0].prp = 1;
    rows[0].status = 15;
    rows[1].prp = 0;
    if (venus_root_view(rows,7) != 0x7f0000)
        return 1;
    for (unsigned i = 0; i < 7; ++i) {
        struct venus_root saved = rows[i];
        uint32_t faults[] = { (i+1)%7, 7, 32, 256+i, UINT32_MAX };
        for (unsigned j = 0; j < 5; ++j) {
            rows[i].segment = faults[j];
            if (venus_root_view(rows,7) != -1)
                return 2;
        }
        rows[i] = saved;
        rows[i].firmware = 3;
        if (venus_root_view(rows,7) != -1)
            return 2;
        rows[i].firmware = 256;
        if (venus_root_view(rows,7) != -1)
            return 2;
        for (size_t j = 0; j < sizeof probes / sizeof probes[0]; ++j) {
            rows[i] = (struct venus_root){i,probes[j].prp,probes[j].status,0};
            if ((venus_root_view(rows,7) != -1) != probes[j].valid)
                return 3;
        }
        rows[i] = saved;
    }
    for (unsigned mask = 0; mask < 128; ++mask) {
        for (size_t j = 0; j < sizeof views / sizeof views[0]; ++j) {
            for (unsigned i = 0; i < 7; ++i) {
                unsigned active = (mask >> i) & 1;
                rows[(i+j)%7] = (struct venus_root){i, active, active*15, views[j].states[i]};
            }
            int expected = expected_dt[mask] + views[j].missing * 65536 +
                           ((mask ^ views[j].present) & ~views[j].missing) * 256;
            if (venus_root_view(rows,7) != expected)
                return 4;
        }
    }
    return 0;
}
