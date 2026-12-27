#include <stddef.h>
#include <stdint.h>

struct item {
    unsigned long code;
    int used;
    double measurements[3];
};

struct snapshot {
    unsigned long header[3];
    struct item entries[64];
};

const uint32_t offsets[] = {
    sizeof(unsigned long), sizeof(int), sizeof(double),
    offsetof(struct item, used), sizeof(struct item),
    offsetof(struct snapshot, entries), sizeof(struct snapshot)
};
