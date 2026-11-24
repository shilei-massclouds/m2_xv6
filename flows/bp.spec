import ../kernel/io.spec
import ../kernel/smp_started.spec

props:

start() -> ():
    requires:
        smp_started.started == False
    actions:
        io.printk()

        # The boot processor's kernel thread runs from boot into the scheduler.
        # User processes can never preempt this thread.
        Preemption.disable()
        smp_started.notify()
        RemoteCpus.enable()
        LocalMultiTasks.enable()

        io.printk()
        ()
    ensures:
        smp_started.started == True
