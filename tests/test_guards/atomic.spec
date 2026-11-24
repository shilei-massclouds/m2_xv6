import worker.spec

guards:
    GuardSmpAtomic(self)

props:

check() -> ():
    requires:
        CV == (0, 0, 0, 0)
    actions:
        ()
    ensures:

check_with_spin_lock() -> ():
    guards:
        GuardSpinLock(self)
    requires:
        CV == (-1, -1, -1, -1)
    actions:
        LocalIrq.enable()
    ensures:
        CV == (0, -1, -1, -1)

call_worker() -> ():
    requires:
    actions:
        worker.check()
    ensures:
