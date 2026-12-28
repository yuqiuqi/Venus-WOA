#include <stdint.h>
#include <stddef.h>
#include "cases.inc"

unsigned venus_logger_truth(const uint8_t *, size_t);

int main(void)
{
    if (venus_logger_truth(NULL, 1))
        return 43;
    for (size_t i = 0; i < sizeof cases / sizeof cases[0]; i++) {
        const struct sample *s = &cases[i];
        if (venus_logger_truth(s->data, s->n) != s->result)
            return s->result ? 41 : 42;
    }
    return 0;
}
