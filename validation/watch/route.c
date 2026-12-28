/* Offline route identity for already resolved parents. No hardware access.
 * Caller supplies n readable bytes, the exact interrupt property.
 * Nonzero = domain in bits 40..47, sense in 32..39, local ID in 0..31.
 * Zero rejects unsupported inputs. No result denotes a Windows resource. */
static unsigned word(const unsigned char *p)
{
    return ((unsigned)p[0] << 24) | ((unsigned)p[1] << 16) |
           ((unsigned)p[2] << 8) | p[3];
}

unsigned long long venus_route(unsigned domain, const unsigned char *p, unsigned n)
{
    if (!p || n != 12) return 0;
    unsigned a = word(p), b = word(p+4), sense = word(p+8), id;
    if (sense != 1 && sense != 4) return 0;
    if (domain == 1) { /* GICv3 SPI */
        if (a || b > 987) return 0;
        id = b + 32;
    } else if (domain == 2) { /* IPCC client and signal */
        if (a > 65535 || b > 65535) return 0;
        id = (a << 16) | b;
        if (id == 0xffffffffu) return 0;
    } else return 0;
    return ((unsigned long long)domain << 40) |
           ((unsigned long long)sense << 32) | id;
}
