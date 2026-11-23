import worker.spec

props:

start() -> ():
    requires:
        CV == (0, 0, 0, 0)
    actions:
        LocalIrq.disable()
        LocalMultiTasks.enable()
        RemoteCpus.enable()
        spin_lock.hold()
    ensures:
        CV == (-1, 1, 1, 1)

hold() -> ():
    guards:
        GuardSpinLock(self)
    requires:
        CV == (-2, 0, 0, 0)
    actions:
        worker.hold()
        spin_lock.check_held()
    ensures:
        CV == (-2, 0, 0, 0)

check_held() -> ():
    requires:
        CV == (-2, 0, 0, 0)
    actions:
        ()
    ensures:

start_wrong_target() -> ():
    requires:
    actions:
        LocalIrq.enable()
        LocalMultiTasks.enable()
        RemoteCpus.enable()
        spin_lock.call_unprotected()
    ensures:

call_unprotected() -> ():
    guards:
        GuardSpinLock(self)
    requires:
        CV == (0, 0, 0, 0)
    actions:
        worker.check()
    ensures:

enable_remote_while_held() -> ():
    guards:
        GuardSpinLock(self)
    requires:
        CV == (-1, -1, -1, -1)
    actions:
        RemoteCpus.enable()
    ensures:
