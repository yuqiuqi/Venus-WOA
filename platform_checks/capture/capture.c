#include <stdint.h>

int venus_codec_screen(uint32_t direction, uint32_t codec, uint32_t width,
                       uint32_t height, uint32_t fps);

/* Local, ordinary realtime HEVC encode pairs with matching input/output
 * dimensions. No output authorizes a session or establishes capture support. */
int venus_capture_pair(uint32_t w, uint32_t h, uint32_t fps,
                       uint32_t w2, uint32_t h2, uint32_t fps2)
{
    if (venus_codec_screen(1, 1, w, h, fps) ||
        venus_codec_screen(1, 1, w2, h2, fps2))
        return -1;

    /* Each accepted stream contributes at most 138240 blocks and
     * 7833600 blocks/s, so both sums fit unsigned 32-bit arithmetic. */
    uint32_t a = ((w + 15u) >> 4) * ((h + 15u) >> 4);
    uint32_t b = ((w2 + 15u) >> 4) * ((h2 + 15u) >> 4);
    int mask = a + b > 173056u ? 1 : 0;
    if (a * fps + b * fps2 > 7833600u)
        mask |= 2;
    return mask;
}
