#include <stdint.h>

/* Local synthetic IDs only. The caller supplies ordinary video dimensions
 * and whole frames per second. Zero means these five fields fit the table. */
int venus_codec_screen(uint32_t direction, uint32_t codec, uint32_t width,
                       uint32_t height, uint32_t fps)
{
    if (direction > 1 || codec > 3 || (direction && codec > 1))
        return -1;
    uint32_t minimum = direction ? 128 : 96;
    uint32_t side = 8192, rate = 960, frame = 138240, throughput = 7833600;
    if (codec == 2) {
        side = 4096;
        rate = 60;
        frame = 36864;
        throughput = 2211840;
    } else if (codec == 3) {
        side = 1920;
        rate = 30;
        frame = 8160;
        throughput = 244800;
    }
    if (width < minimum || height < minimum || width > side || height > side ||
        fps == 0 || fps > rate)
        return -2;

    /* Bounds imply at most 512 blocks per axis and at least 6 (8 for
     * encode), so both block minima follow from the dimension minima. */
    uint32_t blocks = (1 + (width - 1) / 16) * (1 + (height - 1) / 16);
    if (blocks > frame)
        return -3;
    return blocks * fps > throughput ? -4 : 0;
}
