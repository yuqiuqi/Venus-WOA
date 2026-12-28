DefinitionBlock ("", "SSDT", 2, "VENUS", "UCSCHECK", 1)
{
    Method (PICK, 2, NotSerialized)
    {
        If (Arg1 != 3) { Return (Zero) }
        Return (Arg0 == "QRD08350")
    }

    Name (PAIR, ResourceTemplate ()
    {
        I2cSerialBusV2 (8, ControllerInitiated, 400000, AddressingMode7Bit,
            "\\_SB.IC22", 0, ResourceConsumer, , Exclusive, )
        I2cSerialBusV2 (12, ControllerInitiated, 400000, AddressingMode7Bit,
            "\\_SB.IC22", 0, ResourceConsumer, , Exclusive, )
    })
}
