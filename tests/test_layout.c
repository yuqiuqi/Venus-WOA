#include "../tools/layout.h"
#include <stdio.h>

#define REQUIRE(x) do { if (!(x)) return __LINE__; } while (0)

int main(void)
{
    const uint64_t size = 18432000;
    struct layout result = {0};
    struct mode m = {1440, 3200, 1440, 0, size};
    REQUIRE(venus_layout(m, &result));
    REQUIRE(result.pitch == 5760 && result.span == size && result.red == 0);
    m.format = 1;
    m.scanline = 1536;
    REQUIRE(!venus_layout(m, &result));
    REQUIRE(result.red == 0 && result.span == size);
    m.capacity = 19660800;
    REQUIRE(venus_layout(m, &result));
    REQUIRE(result.pitch == 6144 && result.span == m.capacity && result.red == 2);
    --m.capacity;
    REQUIRE(!venus_layout(m, &result));
    m.capacity = UINT64_MAX;
    m.scanline = 1439;
    REQUIRE(!venus_layout(m, &result));
    m.scanline = UINT32_MAX;
    REQUIRE(venus_layout(m, &result));
    REQUIRE(result.span == UINT64_C(54975581376000));
    REQUIRE(!venus_layout(m, NULL));
    m.scanline = 1440;
    m.width = 1080;
    REQUIRE(!venus_layout(m, &result));
    m.width = 1440;
    m.height = 0;
    REQUIRE(!venus_layout(m, &result));
    m.height = 3200;
    for (unsigned i = 2; i < 6; ++i) {
        m.format = i;
        REQUIRE(!venus_layout(m, &result));
    }
    puts("Synthetic GOP layout tests passed");
    return 0;
}
