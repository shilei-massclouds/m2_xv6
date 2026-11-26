import ../kernel/io.spec
import ../kernel/smp_started.spec
import proc.spec
import ../kernel/proc_allocator.spec
import ../kernel/run_q.spec

visibility: CPUSCOPE_CV

initial_cv:
    (0, 0, 1, 1)
    (Global, Global, Nothing, Nothing)

props:
    state: FlowState = FlowState.Running
    inited: Bool = False
    curr_proc: Maybe<ProcRef> = Nothing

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

# Entry
sched_loop() -> ():
    requires:
        self.state == FlowState.Running
        self.inited == True
    actions:
        let next = run_q.pick()
        self.switch_to(next)
    ensures:
        self.state == FlowState.WFI || self.state == FlowState.Running || self.state == FlowState.Switched

switch_to(next: Maybe<ProcRef>) -> ():
    requires:
        match(next, Nothing)
        self.state == FlowState.Running
        self.curr_proc == Nothing
    actions:
        self.state = FlowState.WFI
        ()
    ensures:
        self.state == FlowState.WFI
        self.curr_proc == Nothing

    requires:
        match(next, Just(ref))
        self.state == FlowState.Running
        self.curr_proc == Nothing
        proc_allocator.get_state(ref) == FlowState.Runnable
    actions:
        proc_allocator.set_state(ref, FlowState.Runnable, FlowState.Running)
        self.curr_proc = Just(ref)
        self.state = FlowState.Switched
        ()
    ensures:
        self.state == FlowState.Switched
        self.curr_proc == Just(ref)
        proc_allocator.get_state(ref) == FlowState.Running
