#include <stdint.h>

int venus_bank_index(unsigned, unsigned, unsigned, unsigned, unsigned);

int main(void)
{
    unsigned choices = 0, low = 0, high = 0;
    for (unsigned width = 1; width <= 64; ++width) {
        for (unsigned last = 1; last <= width; ++last) {
            for (unsigned banks = 1; banks <= 13; ++banks) {
                unsigned total = (banks - 1) * width + last;
                /* Walk full banks then the partial tail, independently of division. */
                unsigned pin = 0;
                for (unsigned b = 0; b < banks; ++b) {
                    unsigned size = b + 1 == banks ? last : width;
                    for (unsigned i = 0; i < size; ++i, ++pin)
                        if (venus_bank_index(total, width, banks, total - 1, pin) != (int)b)
                            return 1;
                }
                if (pin != total || venus_bank_index(total, width, banks, total, 0) != -1 ||
                    venus_bank_index(total, width, banks, 0, total) != -1 ||
                    venus_bank_index(total, width, banks + 1, 0, 0) != -1 ||
                    venus_bank_index(total, width, banks - 1, 0, 0) != -1)
                    return 2;
                if (banks == 13) {
                    int result = venus_bank_index(total, width, banks, 640, 320);
                    if (result != -1) {
                        ++choices;
                        low += result == 5;
                        high += result == 6;
                    }
                }
            }
        }
    }
    if (choices != 767 || low != 649 || high != 118)
        return 3;
    if (venus_bank_index(0, 1, 1, 0, 0) != -1 ||
        venus_bank_index(1, 0, 1, 0, 0) != -1 ||
        venus_bank_index(65, 65, 1, 0, 0) != -1 ||
        venus_bank_index(65, 1, 65, 0, 0) != -1 ||
        venus_bank_index(4096, 64, 64, 4095, 4095) != 63 ||
        venus_bank_index(UINT32_MAX, 64, 1, 0, 0) != -1 ||
        venus_bank_index(641, 64, 10, 640, 320) != -1)
        return 4;
    return 0;
}
