#include <stdint.h>
#include "limits.inc"

int venus_codec_screen(uint32_t, uint32_t, uint32_t, uint32_t, uint32_t);

/* Independent quotient test, in padded pixels rather than blocks. */
static int expected(unsigned d, unsigned c, unsigned w, unsigned h, unsigned fps)
{
    if (d > 1 || c > (d ? 1u : 3u))
        return -1;
    const unsigned *p = limits[4*d+c];
    if (w < p[0] || w > p[1] || h < p[2] || h > p[3] || fps < p[8] || fps > p[9])
        return -2;
    unsigned pixels = ((w+15) & ~15u) * ((h+15) & ~15u);
    if (pixels < p[4]*256 || pixels > p[5]*256)
        return -3;
    return pixels > p[7]*256/fps || pixels < (p[6]*256+fps-1)/fps ? -4 : 0;
}

#define COUNT(a) (sizeof(a)/sizeof((a)[0]))
int main(void)
{
    static const unsigned sizes[] = {
        0, 1, 95, 96, 97, 127, 128, 129, 1072, 1080, 1088, 1089,
        1920, 1921, 2160, 2304, 2305, 3840, 4096, 4097, 4320, 4321,
        7680, 8192, 8193, UINT32_MAX
    };
    static const unsigned rates[] = {
        0, 1, 29, 30, 31, 56, 57, 59, 60, 61, 959, 960, 961, UINT32_MAX
    };
    static const unsigned ids[] = {0, 1, 2, 3, 4, UINT32_MAX};
    for (unsigned i=0; i<COUNT(ids); ++i)
        for (unsigned j=0; j<COUNT(ids); ++j)
            for (unsigned a=0; a<COUNT(sizes); ++a)
                for (unsigned b=0; b<COUNT(sizes); ++b)
                    for (unsigned k=0; k<COUNT(rates); ++k) {
                        unsigned d=ids[i], c=ids[j], w=sizes[a], h=sizes[b], f=rates[k];
                        if (venus_codec_screen(d,c,w,h,f) != expected(d,c,w,h,f))
                            return 1;
                    }
    return 0;
}
