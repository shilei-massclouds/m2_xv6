import ../kernel/io.spec
import ../kernel/smp_started.spec

extends scheduler_flow.spec

visibility: CPUSCOPE_CV

initial_cv:
    (0, 0, 1, 1)
    (Global, Global, Nothing, Nothing)

# Entry
start_wait() -> ():
    requires:
        smp_started.wait() == True
        self.state == FlowState.Running || self.state == FlowState.BusyCheck
    actions:
        self.state = FlowState.Running
        ()
    ensures:
        smp_started.wait() == True
        self.state == FlowState.Running
    nexthop: init_once()

    requires:
        smp_started.wait() == False
        self.state == FlowState.Running || self.state == FlowState.BusyCheck
    actions:
        self.state = FlowState.BusyCheck
        ()
    ensures:
        self.state == FlowState.BusyCheck
    nexthop: start_wait()

# Entry
init_once() -> ():
    requires:
        self.state == FlowState.Running
        self.inited == False
        smp_started.started == True
    actions:
        io.printk()
        # kvm.inithart();  // turn on paging
        # trap.inithart(); // install kernel trap vector
        # plic.inithart(); // ask PLIC for device interrupts
        self.inited = True

        ()
    ensures:
        self.inited == True
    nexthop: sched_loop()
