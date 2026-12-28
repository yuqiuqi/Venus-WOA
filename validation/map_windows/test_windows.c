#include <stdint.h>
#include <stddef.h>
#include "cases.inc"

int venus_windows(const uint8_t *, size_t, size_t, uint32_t, uint8_t *);

static uint8_t many[48*1025];

static int observe(const uint8_t *data, size_t bytes, size_t stride, uint32_t version,
                   int expected, const uint8_t *output)
{
    uint8_t guarded[50];
    for (unsigned j = 0; j < 50; ++j)
        guarded[j] = 0xab;
    int result = venus_windows(data, bytes, stride, version, guarded+1);
    if (result != expected || guarded[0] != 0xab || guarded[49] != 0xab)
        return 1;
    for (unsigned j = 0; j < 48; ++j)
        if (guarded[j+1] != (output ? output[j] : 0))
            return 1;
    return 0;
}

int main(void)
{
    for (size_t i = 0; i < sizeof cases / sizeof cases[0]; ++i) {
        const struct sample *s = cases+i;
        if (observe(s->data, 48*s->count, 48, 1, s->valid, s->out))
            return s->valid ? 41 : 42;
    }
    /* Force a misaligned input base. */
    _Alignas(8) uint8_t shifted[241];
    for (unsigned i = 0; i < 240; ++i)
        shifted[i+1] = cases[1].data[i];
    if (observe(shifted+1, 240, 48, 1, 1, cases[1].out))
        return 46;

    for (unsigned i = 0; i < 1025; ++i) {
        many[i*48+9] = (uint8_t)(i << 4);
        many[i*48+10] = (uint8_t)(i >> 4);
        many[i*48+24] = 1;
    }
    if (observe(many, 1024*48, 48, 1, 1, NULL) ||
        observe(many, sizeof many, 48, 1, 0, NULL))
        return 43;
    if (venus_windows(many, 48, 48, 1, NULL) ||
        observe(NULL, 48, 48, 1, 0, NULL) ||
        observe(many, 0, 48, 1, 0, NULL) ||
        observe(many, 48, 48, 0, 0, NULL) ||
        observe(many, 48, 48, 257, 0, NULL) ||
        observe(many, 48, 40, 1, 0, NULL) ||
        observe(many, 48, 56, 1, 0, NULL))
        return 44;
    for (unsigned n = 1; n < 96; ++n)
        if (n != 48 && observe(many, n, 48, 1, 0, NULL))
            return 45;
    return 0;
}
