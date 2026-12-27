/* C11 declarations for detached comparisons only. Include from the repository root.
 * See docs/research/signatures.md and each provider for span and result contracts.
 * No driver entry point, platform types, firmware or device access. */
#ifndef VENUS_OFFLINE_H
#define VENUS_OFFLINE_H

#include <stddef.h>
#include <stdint.h>
#include "../tools/battery.h"
#include "../tools/buttons.h"
#include "../tools/camera.h"
#include "../tools/finger.h"
#include "../tools/gamut.h"
#include "../tools/gpi.h"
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

/* audits/accessory/accessory.c */
int venus_accessory_diff(const uint8_t *b, size_t nb, const uint8_t *s, size_t ns);

/* audits/clone/clone.c */
int venus_clone_observation(const uint32_t *words, size_t count);

/* audits/ddr/ddr.c */
int venus_interval_relation(uint64_t a, uint64_t n, uint64_t b, uint64_t m);

/* audits/gcd/gcd.c */
int venus_gcd_pair(
    uint64_t base, uint64_t size, unsigned typed, unsigned owned,
    uint64_t next, uint64_t length, unsigned bits);

/* audits/handoff/handoff.c */
int venus_handoff_paths(unsigned option, unsigned system, unsigned runtime, unsigned used);
int venus_stack_evidence(
    uint64_t heap, uint64_t bytes, uint64_t named, uint64_t size,
    uint64_t entry, uint64_t length);

/* audits/iso/iso.c */
int venus_iso_evidence(unsigned high, unsigned raw, uint32_t us, unsigned pipe, uint32_t packets);

/* audits/ordinary/ordinary.c */
int venus_ordinary_observation(const uint32_t *v, size_t count);

/* audits/ucsi/ucsi.c */
int venus_ucsi_classify(
    const uint8_t *data, size_t len, uint32_t offset, unsigned pending,
    unsigned prior_audio);

/* contracts/adreno/adreno.c */
int venus_adreno_coverage(const uint32_t (*rows)[2], size_t count, uint32_t base, uint32_t size);

/* contracts/banks/banks.c */
int venus_bank_index(
    unsigned total, unsigned width, unsigned slots, unsigned highest_reference,
    unsigned query);

/* contracts/codec/codec.c */
int venus_codec_screen(
    uint32_t direction, uint32_t codec, uint32_t width, uint32_t height,
    uint32_t fps);

/* contracts/gpio/gpio.c */
int venus_gpio_domain(const uint8_t *p, size_t n);

/* contracts/hfi/hfi.c */
int venus_hfi_compare(const uint8_t *p, size_t size);

/* contracts/hrv/hrv.c */
int venus_hrv_compare(uint32_t tier, uint32_t jtag, uint32_t family, uint32_t revision);

/* contracts/pair/pair.c */
int venus_gpio_pair(const uint8_t *a, size_t na, const uint8_t *b, size_t nb);

/* contracts/polarity/polarity.c */
int venus_active_both(
    unsigned revision, unsigned mask, unsigned pin, const uint64_t *package,
    size_t count);

/* contracts/revision/revision.c */
int venus_revision_compare(const uint8_t *compat, size_t n, const uint8_t *id, size_t m);

/* contracts/video/video.c */
int venus_video_compare(
    const uint8_t *data, size_t size, uint32_t base, uint32_t bytes,
    uint32_t spi, uint32_t line);

/* platform_checks/adc/adc.c */
int venus_adc_pair(const uint8_t *data, size_t length);

/* platform_checks/amps/amps.c */
int venus_amp_pair(const uint8_t *data, size_t size, uint32_t tlmm);

/* platform_checks/capacity/capacity.c */
int venus_capacity_consensus(
    const uint8_t *events, size_t count, uint64_t delay_ms,
    const uint8_t *frame, size_t size);

/* platform_checks/capture/capture.c */
int venus_capture_pair(
    uint32_t w, uint32_t h, uint32_t fps, uint32_t w2, uint32_t h2,
    uint32_t fps2);

/* platform_checks/debounce/debounce.c */
int venus_volume_trace(const uint32_t *p, size_t n);

/* platform_checks/dsp/dsp.c */
int venus_dsp_map(const uint8_t *data, size_t size);

/* platform_checks/epss/epss.c */
int venus_epss_compare(
    const uint8_t *p, size_t size, uint32_t uid, uint32_t provider,
    uint32_t word);

/* platform_checks/events/event.c */
int venus_event_compare(const uint8_t *p, size_t size);

/* platform_checks/first/first.c */
int venus_first_irq(const uint64_t *v, size_t n);

/* platform_checks/infrared/infrared.c */
int venus_ir_observation(uint32_t mask, uint32_t factor, uint32_t index, uint32_t divider);

/* platform_checks/ipa/ipa.c */
int venus_ipa_resources(const uint8_t *data, size_t size);

/* platform_checks/ipcc/ipcc.c */
int venus_ipcc_key(const uint8_t *p, size_t size, uint32_t provider);

/* platform_checks/mask/mask.c */
int venus_pm01_support(const uint8_t *p, size_t capacity, uint32_t status, uint64_t information);

/* platform_checks/notify/notify.c */
int venus_notify_delta(const uint32_t *v, size_t count);

/* platform_checks/parent/parent.c */
int64_t venus_idle_us(const uint32_t *p, size_t count, unsigned cluster, unsigned metric);

/* platform_checks/pdc/pdc.c */
int venus_pdc_spi(const uint32_t (*ranges)[3], size_t count, uint32_t pin);

/* platform_checks/presence/presence.c */
int venus_presence(const uint32_t *t, size_t count, const uint8_t *p, size_t size);

/* platform_checks/residency/residency.c */
int venus_sleep_stat(
    const uint8_t *p, size_t n, unsigned profile, const uint32_t *tags,
    uint32_t hz, unsigned row, unsigned field, uint64_t *out);

/* platform_checks/satellite/satellite.c */
int venus_satellite_used(const uint8_t *p, size_t length, uint32_t version);

/* platform_checks/scss/scss.c */
int venus_scss_diff(const uint8_t *a, size_t na, const uint8_t *dt, size_t nd);

/* platform_checks/slots/slots.c */
int venus_slot_map(
    uint32_t slots, uint32_t executors, uint32_t concurrency,
    const uint8_t *data, size_t length);

/* platform_checks/smmu/smmu.c */
int venus_smmu_position(const uint8_t *dt, size_t n, const uint8_t *raw, size_t m, size_t index);

/* platform_checks/sms/sms.c */
int venus_sms_conflicts(
    uint32_t limit, uint32_t before, uint32_t previous, uint32_t after,
    uint32_t current, uint32_t completed, uint32_t indicated);

/* platform_checks/tag/tag.c */
int venus_tag_history(uint32_t initial, uint32_t request, const uint32_t *words, size_t count);

/* platform_checks/temperature/temperature.c */
int venus_temperature_conflicts(uint32_t word);

/* platform_checks/thermal/thermal.c */
int venus_zone_snapshot(
    const char *board, size_t length, uint32_t subtype, uint32_t sta59,
    uint32_t sta38, const uint8_t *p, size_t n, uint32_t epoch);

/* platform_checks/wait/wait.c */
int64_t venus_wait_mask(const uint8_t *p, size_t length, uint32_t sample);

/* platform_checks/wired/wired.c */
int64_t venus_usb_observation(
    const uint8_t *trace, size_t length, const uint8_t *frame,
    size_t size);

/* platform_checks/zones/zones.c */
int venus_zone_pair(
    const char *board, size_t length, uint32_t subtype, uint32_t sta59,
    uint32_t sta38);

#endif
