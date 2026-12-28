DefinitionBlock ("", "SSDT", 2, "VENUS", "ROOTTEST", 1)
{
    Method (SHOW, 1, NotSerialized)
    {
        If (Arg0 == One) { Return (15) }
        Return (Zero)
    }
}
