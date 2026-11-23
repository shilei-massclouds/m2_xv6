props:

local_irq_enable() -> ():
    requires:
        CV == (0, 0, 0, 0)
    actions:
        LocalIrq.enable()
    ensures:
        CV == (1, 0, 0, 0)

local_irq_disable() -> ():
    requires:
        CV == (0, 0, 0, 0)
    actions:
        LocalIrq.disable()
    ensures:
        CV == (-1, 0, 0, 0)

preemption_enable() -> ():
    requires:
        CV == (0, 0, 0, 0)
    actions:
        Preemption.enable()
    ensures:
        CV == (0, 1, 0, 0)

preemption_disable() -> ():
    requires:
        CV == (0, 0, 0, 0)
    actions:
        Preemption.disable()
    ensures:
        CV == (0, -1, 0, 0)

local_multi_tasks_enable() -> ():
    requires:
        CV == (0, 0, 0, 0)
    actions:
        LocalMultiTasks.enable()
    ensures:
        CV == (0, 1, 0, 0)

remote_cpus_enable() -> ():
    requires:
        CV == (0, 0, 0, 0)
    actions:
        RemoteCpus.enable()
    ensures:
        CV == (0, 0, 1, 1)

local_irq_contention() -> ():
    requires:
    actions:
        LocalIrq.enable()
        primitives.check_local_irq()
    ensures:

check_local_irq() -> ():
    requires:
    actions:
        ()
    ensures:
