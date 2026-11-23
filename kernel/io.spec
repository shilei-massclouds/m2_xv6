import ../drivers/console.spec

props:

printk() -> ():
    guards:
        GuardSpinLock(self)

    requires:
    actions:
        console.sync_putc()
    ensures:
