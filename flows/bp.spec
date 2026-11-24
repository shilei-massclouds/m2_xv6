import ../kernel/io.spec
import ../kernel/smp_started.spec

visibility: CPUSCOPE_CV

props:

start() -> ():
    requires:
        smp_started.started == False
    actions:
        io.printk()

        # bp will never be preempted.
        Preemption.disable()
        # marker: cpu competitors will appear.
        RemoteCpus.enable()
        smp_started.notify()

        # marker: local task competitors will appear.
        LocalMultiTasks.enable()

        io.printk()
        ()
    ensures:
        smp_started.started == True
