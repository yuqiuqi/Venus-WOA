/* Compare the separately compiled helper to a division-based capacity test. */
#include "../tools/layout.h"

extern int venus_check(struct mode, struct layout *);

#define COUNT(a) (sizeof(a) / sizeof((a)[0]))

int main(void)
{
    const uint32_t widths[] = {0, 1439, 1440, 1441};
    const uint32_t heights[] = {0, 3199, 3200, 3201};
    const uint32_t strides[] = {0, 1439, 1440, 1441, 1536, 1u << 30, UINT32_MAX};
    const uint32_t formats[] = {0, 1, 2, 3, 4, UINT32_MAX};
    unsigned count = 0;
    for (unsigned i = 0; i < COUNT(widths); ++i)
    for (unsigned j = 0; j < COUNT(heights); ++j)
    for (unsigned k = 0; k < COUNT(strides); ++k)
    for (unsigned l = 0; l < COUNT(formats); ++l) {
        uint64_t bytes = UINT64_C(12800) * strides[k];
        const uint64_t sizes[] = {0, 1, 35u << 20, 36u << 20, UINT64_MAX,
                                  bytes ? bytes - 1 : 0, bytes, bytes + 1};
        for (unsigned t = 0; t < COUNT(sizes); ++t) {
            struct mode m = {widths[i], heights[j], strides[k], formats[l], sizes[t]};
            struct layout out = {13, 17, 19};
            int expect = m.width == 1440 && m.height == 3200 && m.scanline >= 1440 &&
                         m.format <= 1 && m.capacity / 12800 >= m.scanline;
            if (venus_check(m, &out) != expect)
                return 1;
            if (expect) {
                if (out.pitch != bytes / 3200 || out.span != bytes || out.red != 2 * m.format)
                    return 2;
            } else if (out.pitch != 13 || out.span != 17 || out.red != 19) {
                return 3;
            }
            ++count;
        }
    }
    struct mode valid = {1440, 3200, 1440, 0, 18432000};
    return count == 5376 && !venus_check(valid, 0) ? 0 : 4;
}
