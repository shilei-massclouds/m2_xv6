import uart.spec

props:

sync_putc() -> ():
    protected_by:
        io

    requires:
    actions:
        uart.putc_sync()
    ensures:
