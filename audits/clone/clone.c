/* Synthetic post-setup observations only. No device interface or control output. */
#include <stddef.h>
#include <stdint.h>

int venus_clone_observation(const uint32_t *words, size_t count)
{
    if (!words || count != 7)
        return -1;
    const uint32_t max = 8191;
    const uint32_t prior = words[0], cap = words[1], state = words[2];
    const uint32_t raw = words[3], after = words[4], events = words[5], payload = words[6];
    if (prior > max || cap > max || state > max)
        return 0;
    /* At setup the cached level is zero, but the separate clone cap is full. */
    if (prior + cap != max && !(prior == max && cap == max))
        return 0;
    if (state == prior)
        return after == cap && events == 0 && payload == 0;
    return after == max - state && events == 1 &&
           payload == (raw < after ? raw : after);
}
