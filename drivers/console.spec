import uart.spec

props:

sync_putc() -> ():
    requires:
    actions:
        uart.putc_sync()
    ensures:
