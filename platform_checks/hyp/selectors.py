"""Pure four-slot PPI comparison for the static E04 audit."""
from tools import cpu
from tools.ufs import check


def select(mapped, hyp, available):
    """Compare candidate INTIDs under hypothetical ARM64 Linux conditions."""
    check(type(hyp) is bool and type(available) is bool and (not hyp or available),
          "inconsistent mode")
    live = [v for v in mapped if v is not None]
    check(len(mapped) == 4 and all(type(v) is int and 16 <= v <= 31 for v in live)
          and len(set(live)) == len(live), "unnamed PPI projection")
    if hyp:
        return mapped[3]
    if not available and mapped[2] is not None:
        return mapped[2]
    return mapped[1]


def decode(words):
    check(len(words) == 12 and all(type(v) is int for v in words), "four triples")
    routes = [cpu.irq(words[i:i+3], 1) for i in range(0, 12, 3)]
    check(all(flags == 0xff08 for _, flags in routes), "snapshot flags")
    result = tuple(n for n, _ in routes)
    check(len(set(result)) == 4, "overlap")
    return result
