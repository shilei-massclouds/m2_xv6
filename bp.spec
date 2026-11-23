props:

start() -> ():
    requires:
    actions:
        LocalIrq.enable()
        LocalMultiTasks.enable()
        RemoteCpus.enable()
        obj0.op0(0)
        obj1.op0(0)
        ()
    ensures:
