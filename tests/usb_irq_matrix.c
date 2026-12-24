#include "../tools/usb_irq.h"
#include <irq_cases.inc>

int main(void)
{
    const struct row *r = rows;
    if (r->want != 0 || venus_usb_irq_diff(r->data, r->size, r->route, r->count) != 0)
        return 5;
    if (venus_usb_irq_diff(NULL, r->size, r->route, r->count) != -1 ||
        venus_usb_irq_diff(r->data, r->size, NULL, r->count) != -1)
        return 1;
    for (size_t i = 0; i < sizeof(rows) / sizeof(rows[0]); ++i) {
        r = rows + i;
        int got = venus_usb_irq_diff(r->data, r->size, r->route, r->count);
        if (got != r->want)
            return r->want < 0 ? 2 : (r->want == 0 ? 3 : 4);
    }
    return 0;
}
