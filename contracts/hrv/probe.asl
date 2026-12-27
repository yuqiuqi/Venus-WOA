DefinitionBlock ("", "DSDT", 2, "VENLAB", "NUMTEST", 1)
{
    Method (PROJ, 3, Serialized)
    {
        Local0 = (Arg0 % 16) + (16 * ((Arg1 >> 28) % 16))
        If (Arg2 == 105) { Return (6144 + Local0) }
        Return (Local0)
    }
}
