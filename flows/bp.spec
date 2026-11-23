import ../kernel/io.spec
import ../kernel/smp_started.spec

props:

start() -> ():
    requires:
    actions:
        io.printk()

        Preemption.disable()
        smp_started.notify()
        RemoteCpus.enable()
        LocalMultiTasks.enable()

        io.printk()
        ()
    ensures:
