/* One synthetic process exercises the helper ABI across translation units. */
#include "../tools/battery.h"
#include "../tools/buttons.h"
#include "../tools/camera.h"
#include "../tools/finger.h"
#include "../tools/gpi.h"
#include "../tools/gamut.h"
#include "../tools/h4.h"
#include "../tools/haptic.h"
#include "../tools/layout.h"
#include "../tools/nfc.h"
#include "../tools/panel.h"
#include "../tools/pci_intx.h"
#include "../tools/rtc.h"
#include "../tools/storage.h"
#include "../tools/swr.h"
#include "../tools/tm7.h"
#include "../tools/ufs_clock.h"
#include "../tools/usb_irq.h"

int venus_check(struct mode m, struct layout *out);

int main(void)
{
    static const uint32_t ids[] = {843, 324, 326, 327, 839, 842, 68, 1099};
    struct mode m = {1440, 3200, 1440, 1, 18432000};
    struct layout out;
    if (!venus_check(m, &out) || out.span != m.capacity || out.red != 2)
        return 1;
    --m.capacity;
    if (venus_check(m, &out))
        return 2;
    if (venus_overlap(0, UINT32_MAX, 0, UINT32_MAX) != 4294967295LL ||
        venus_overlap(UINT32_MAX, 2, 0, 1) != -1 ||
        venus_mask_match(3, 1, 2) != 1 || venus_spi_match(0, 602, 4, 634) != 1)
        return 3;
    if (venus_tm7_slot(ids, 8, 3, 75) != 0 || venus_tm7_slot(ids, 8, 4, 75) != 7)
        return 4;
    if (venus_battery_sample(NULL, 3, 0, NULL, 24) != -1 ||
        venus_finger(NULL, 8) != -1 || venus_panel_us(NULL, 9) != -1 ||
        venus_tx_index(NULL, 32) != -1 || venus_usb_irq_diff(NULL, 20, NULL, 2) != -1 ||
        venus_button_diff(NULL, 26) != -1 || venus_haptic_diff(NULL, 96) != -1 ||
        venus_ufs_clocks(NULL, 144) || venus_nfc_matches(0, NULL, 65) ||
        venus_gpi_pair(NULL, 48, 1, 1, 1))
        return 5;
    uint8_t stamp[16] = {0xe3, 7, 1, 0};
    if (venus_efi_calendar(stamp, sizeof stamp))
        return 6;
    stamp[3] = 1;
    if (!venus_efi_calendar(stamp, sizeof stamp))
        return 6;
    if (venus_pci_intx(NULL, 160, 1, 0) != -1)
        return 7;
    static const uint8_t event[] = {4, 1, 1, 0xfd};
    if (venus_h4_prefix(event, sizeof event) != 4 || venus_h4_prefix(event + 3, 1) != -2)
        return 8;
    static const uint8_t empty[40] = {0};
    if (venus_camera_diff(empty, sizeof empty, 0) != 536)
        return 9;
    static const uint8_t triangle[32] = {
        0,0,0,1, 0,0,0,1, 0,0,0,0, 0,0,0,0,
        0,0,0,4, 0,0,0,0, 0,0,0,0, 0,0,0,4
    };
    if (venus_white_inside(triangle, 32) != 1)
        return 10;
    return 0;
}
