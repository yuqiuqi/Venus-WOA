#include <stddef.h>
#include <stdint.h>

int venus_thermal_targets(const char *, size_t, uint32_t, uint32_t, const uint32_t *, size_t);
#include "cases.inc"

int main(void)
{
    static const uint32_t initial[5] = {0,15,15,15,0};
    const char *name = "MTP08350";
    if (venus_thermal_targets(name,8,UINT32_MAX,UINT32_MAX,initial,5) != 4 ||
        venus_thermal_targets(NULL,8,0,0,initial,5) != -1 ||
        venus_thermal_targets(name,7,0,0,initial,5) != -1 ||
        venus_thermal_targets(name,9,0,0,initial,5) != -1 ||
        venus_thermal_targets("CDP08350",8,0,0,initial,5) != -1 ||
        venus_thermal_targets("MTP08351",8,0,0,initial,5) != -1 ||
        venus_thermal_targets(name,8,0,0,NULL,5) != -1 ||
        venus_thermal_targets(name,8,0,0,initial,4) != -1 ||
        venus_thermal_targets(name,8,0,0,initial,6) != -1 ||
        venus_thermal_targets(name,8,0,0,initial,SIZE_MAX) != -1)
        return 1;
    for (size_t i = 0; i < sizeof rows / sizeof rows[0]; ++i)
        if (venus_thermal_targets(rows[i].name,8,rows[i].type,rows[i].port,
                                  rows[i].status,5) != rows[i].expected)
            return 2;
    return 0;
}
