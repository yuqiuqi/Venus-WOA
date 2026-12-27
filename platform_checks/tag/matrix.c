#include <stddef.h>
#include <stdint.h>

int venus_tag_history(uint32_t, uint32_t, const uint32_t *, size_t);

static const struct {
    uint32_t initial, request, count;
    int result;
    uint32_t words[10];
} vectors[] = {
#include "tag.inc"
};

int main(void)
{
    if (venus_tag_history(1, 1, NULL, 2) != -1)
        return 2;
    for (unsigned i = 0; i < sizeof vectors / sizeof vectors[0]; ++i) {
        if (venus_tag_history(vectors[i].initial, vectors[i].request, vectors[i].words,
                              vectors[i].count) != vectors[i].result)
            return 1;
    }
    const uint32_t repeat[10] = {0,1,0,1,0,1,0,1,0,1};
    if (venus_tag_history(1, 1, repeat, SIZE_MAX) != -1)
        return 3;
    return 0;
}
