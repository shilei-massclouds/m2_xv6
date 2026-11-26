import cpu_scoped.spec
import method_scoped.spec

props:

object_scope() -> ():
    requires:
    actions:
        RemoteCpus.enable()
        cpu_scoped.observe_remote()
    ensures:
        CV == (0, 0, 1, 1)

method_scope() -> ():
    requires:
    actions:
        RemoteCpus.enable()
        method_scoped.cpu_scope()
    ensures:

task_private_scope() -> ():
    requires:
    actions:
        LocalIrq.enable()
        LocalMultiTasks.enable()
        RemoteCpus.enable()
        method_scoped.task_private_scope()
    ensures:
        CV == (1, 1, 1, 1)

unmarked_sibling() -> ():
    requires:
    actions:
        RemoteCpus.enable()
        method_scoped.default_scope()
    ensures:

full_scope_override() -> ():
    requires:
    actions:
        RemoteCpus.enable()
        cpu_scoped.force_full_scope()
    ensures:

call_default() -> ():
    requires:
    actions:
        RemoteCpus.enable()
        cpu_scoped.call_default()
    ensures:

local_irq_contention() -> ():
    requires:
    actions:
        LocalIrq.enable()
        RemoteCpus.enable()
        cpu_scoped.check()
    ensures:

remote_protection(full_scope: Bool) -> ():
    requires:
    actions:
        RemoteCpus.enable()
        visibility_runner.under_spin_lock(full_scope)
    ensures:
        CV == (0, 0, 1, 1)

under_spin_lock(full_scope: Bool) -> ():
    guards:
        GuardSpinLock(self)
    requires:
        CV == (-1, -1, 0, 0)
        full_scope
    actions:
        method_scoped.default_scope()
    ensures:
    requires:
        CV == (-1, -1, 0, 0)
        full_scope == False
    actions:
        cpu_scoped.check()
    ensures:

local_protection() -> ():
    requires:
    actions:
        LocalIrq.enable()
        LocalMultiTasks.enable()
        visibility_runner.under_atomic_guard()
    ensures:

under_atomic_guard() -> ():
    guards:
        GuardSmpAtomic(self)
    requires:
        CV == (0, 0, -1, -1)
    actions:
        cpu_scoped.check()
    ensures:
