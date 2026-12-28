DefinitionBlock ("", "SSDT", 2, "VENUS", "TGTTEST", 1)
{
    // Synthetic presence bits for TZ59, TZ38, MBS2, MSKN and PCI6.
    // Only MTP08350 and QRD08350 are supplied.
    Method (BITS, 3, NotSerialized)
    {
        Local0 = 2
        If (Arg0 == "QRD08350")
        {
            If (Arg1 == 4) { Local0 = One }
            If (Arg1 == 2) { Local0 = 3 }
        }
        If (Arg1 != One) { Local0 |= 12 }
        If (Arg2 == One) { Local0 |= 16 }
        Return (Local0)
    }
}
