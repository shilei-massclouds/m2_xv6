props:

start() -> ():
    requires:
    actions:
        LocalIrq.enable()
        Preemption.enable()
        LocalMultiTasks.enable()
        RemoteCpus.enable()
        obj0.op0(0)
        ()
    ensures:
