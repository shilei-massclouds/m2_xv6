import ../../sync/spinlock.spec
props:

hold() -> ():
    guards:
        GuardSpinLock(self)
    requires:
        CV == (-3, -1, -1, -1)
    actions:
        LocalIrq.disable()
    ensures:
        CV == (-4, -1, -1, -1)

check() -> ():
    requires:
    actions:
        ()
    ensures:

release_without_own_lock() -> ():
    visibility: CPUSCOPE_CV
    requires:
    actions:
        SpinLock.release(self)
    ensures:
