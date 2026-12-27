#include "../tools/h4.h"
#include <h4.inc>

int main(void)
{
    static uint8_t storage[1032];
    uint8_t *p = storage + 1;
    if (venus_h4_prefix(NULL, 0) != -1 || venus_h4_prefix(NULL, 1) != -1)
        return 1;
    for (unsigned type = 0; type < 256; ++type) {
        p[0] = (uint8_t)type;
        if (venus_h4_prefix(p, 0) != 0 || venus_h4_prefix(p, 1) != types[type])
            return 2;
    }
    for (unsigned length = 0; length <= 65535; ++length) {
        p[0] = 2;
        p[1] = 0xfc;
        p[2] = 0xfd;
        p[3] = (uint8_t)length;
        p[4] = (uint8_t)(length >> 8);
        int want = length > 1021 ? -1 : (int)length + 5;
        if (venus_h4_prefix(p, 1026) != want)
            return 3;
    }
    for (size_t i = 0; i < sizeof(headers)/sizeof(headers[0]); ++i) {
        for (size_t j = 0; j < 5; ++j)
            p[j] = headers[i].prefix[j];
        for (size_t n = 0; n <= 1030; ++n) {
            int want = n < headers[i].total ? 0 : (int)headers[i].total;
            if (venus_h4_prefix(p, n) != want)
                return 4;
        }
    }
    const uint8_t stream[] = {4, 0xff, 3, 0xfc, 0xfd, 0xfe, 2, 0, 0, 0, 0, 0xfd, 4, 1, 0};
    if (venus_h4_prefix(stream, sizeof stream) != 6 ||
        venus_h4_prefix(stream + 6, sizeof stream - 6) != 5 ||
        venus_h4_prefix(stream + 11, sizeof stream - 11) != -2 ||
        venus_h4_prefix(stream + 12, sizeof stream - 12) != 3)
        return 5;
    /* The out-of-profile length is unknowable until byte five arrives. */
    const uint8_t oversized[] = {2, 0, 0, 0xfe, 3};
    if (venus_h4_prefix(oversized, 4) != 0 || venus_h4_prefix(oversized, 5) != -1)
        return 6;
    return 0;
}
