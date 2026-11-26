import ../kernel/io.spec
import ../kernel/smp_started.spec
import proc.spec
import ../kernel/proc_allocator.spec
import ../kernel/run_q.spec

visibility: CPUSCOPE_CV

props:
    state: FlowState = FlowState.Running
    inited: Bool = False
    curr_proc: Maybe<ProcRef> = Nothing

# Entry
start_wait() -> ():
    requires:
        self.state == FlowState.Running
    actions:
        self.poll_start()

        ()
    ensures:
        # The entry path runs bp.start before this check.
        self.state == FlowState.Running
    nexthop: init_once()

poll_start() -> ():
    requires:
        self.state == FlowState.Running || self.state == FlowState.BusyCheck
    actions:
        let ready = smp_started.wait()
        self.update_wait_state(ready)
    ensures:
        (ready && self.state == FlowState.Running) || (ready == False && self.state == FlowState.BusyCheck)

update_wait_state(ready: Bool) -> ():
    requires:
        ready == True
    actions:
        self.state = FlowState.Running
        ()
    ensures:

    requires:
        ready == False
    actions:
        self.state = FlowState.BusyCheck
        ()
    ensures:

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
