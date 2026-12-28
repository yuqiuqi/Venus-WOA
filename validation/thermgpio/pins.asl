DefinitionBlock ("", "SSDT", 2, "VENUS", "PINTEST", 1)
{
    Name (PINS, ResourceTemplate ()
    {
        GpioInt (Edge, ActiveHigh, Exclusive, PullUp, 0,
                 "\\_SB.PM01", 0, ResourceConsumer, , ) { 192 }
        GpioInt (Edge, ActiveHigh, Shared, PullUp, 0,
                 "\\_SB.PM01", 0, ResourceConsumer, , ) { 256 }
        GpioInt (Edge, ActiveHigh, Shared, PullUp, 0,
                 "\\_SB.PM01", 0, ResourceConsumer, , ) { 320 }
        GpioInt (Edge, ActiveHigh, Shared, PullUp, 0,
                 "\\_SB.PM01", 0, ResourceConsumer, , ) { 384 }
    })
}
