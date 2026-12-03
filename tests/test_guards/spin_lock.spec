import ../../sync/spinlock.spec
import worker.spec
import atomic.spec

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

release_twice() -> ():
    guards:
        GuardSpinLock(self)
    requires:
    actions:
        SpinLock.release(self)
        SpinLock.release(self)
    ensures:

try_release_from_worker() -> ():
    guards:
        GuardSpinLock(self)
    requires:
    actions:
        worker.release_without_own_lock()
    ensures:

check_smp_atomic() -> ():
    requires:
    actions:
        LocalIrq.enable()
        LocalMultiTasks.enable()
        RemoteCpus.enable()
        atomic.check()
        atomic.check_with_spin_lock()
    ensures:
        CV == (1, 1, 1, 1)

call_other_under_smp_atomic() -> ():
    requires:
    actions:
        LocalIrq.enable()
        LocalMultiTasks.enable()
        RemoteCpus.enable()
        atomic.call_worker()
    ensures:
