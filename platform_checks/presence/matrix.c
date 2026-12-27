#include <stdint.h>
#include <stddef.h>

int venus_presence(const uint32_t *, size_t, const uint8_t *, size_t);

struct test {
    uint32_t trace[17];
    unsigned count;
    uint8_t reply[25];
    unsigned length;
    int expected;
};

static const struct test cases[] = {
#include "cases.inc"
};

int main(void)
{
    uint8_t data[26];
    const uint32_t trace[] = {1,1,1,9,9,0,17,17,0,17};
    const uint8_t good[24] = {10,128,0,0,1,0,0,0,48,0,0,0,2,0,0,0,1};
    if (venus_presence(trace, 10, good, 24) != 0)
        return 2;
    if (venus_presence(NULL, 10, good, 24) != -1 ||
        venus_presence(trace, 10, NULL, 24) != -1 ||
        venus_presence(trace, SIZE_MAX, good, 24) != -1 ||
        venus_presence(trace, 10, good, SIZE_MAX) != -1)
        return 3;
    for (unsigned i = 0; i < sizeof cases / sizeof cases[0]; ++i) {
        const struct test *t = &cases[i];
        for (unsigned j = 0; j < 25; ++j)
            data[j+1] = t->reply[j];
        if (venus_presence(t->trace, t->count, data+1, t->length) != t->expected)
            return 1;
    }
    return 0;
}
