/* Exact isolated resource fingerprints only. No namespace resolution.
 * Return 1 for TSC5, 2 for its V2 rendering, 3 for the SPI lab control.
 * Caller supplies n readable bytes. Zero means outside these profiles. */
static unsigned le16(const unsigned char *p)
{
    return p[0] | ((unsigned)p[1] << 8);
}

unsigned venus_serial_profile(const unsigned char *p, unsigned n)
{
    if (!p || (n != 28 && n != 31)) return 0;
    unsigned spi = p[5] == 2;
    unsigned t = spi ? 9 : 6;
    if (n != 22 + t || p[0] != 142 || le16(p+1) != 19+t ||
        p[4] || (!spi && p[5] != 1) || p[6] != 2 || le16(p+7) ||
        p[9] != 1 || le16(p+10) != t) return 0;
    const char *path = spi ? "\\_SB.LAB0" : "\\_SB.I2C5";
    for (unsigned i = 0; i < 10; ++i)
        if (p[12+t+i] != (unsigned char)path[i]) return 0;
    unsigned hz = le16(p+12) | (le16(p+14) << 16);
    if (spi)
        return p[3] == 2 && hz == 123456 && p[16] == 8 && !p[17] &&
               p[18] == 1 && le16(p+19) == 5 ? 3 : 0;
    return (p[3] == 1 || p[3] == 2) && hz == 400000 && le16(p+16) == 56 ? p[3] : 0;
}
