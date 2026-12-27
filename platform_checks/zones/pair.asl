DefinitionBlock ("", "SSDT", 2, "VENUS", "PAIRTEST", 1)
{
    Method (MASK, 2, NotSerialized)
    {
        Local0 = Zero
        If ((Arg0 == "QRD08350") && ((Arg1 == 2) || (Arg1 == 4)))
        {
            Local0 = One
        }
        If (!((Arg0 == "QRD08350") && (Arg1 == 4)))
        {
            Local0 |= 2
        }
        Return (Local0)
    }
}
