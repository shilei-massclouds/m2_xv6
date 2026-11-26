import ../kernel/io.spec
import ../kernel/smp_started.spec
import proc.spec
import ../kernel/proc_allocator.spec
import ../kernel/init_proc.spec
import ../kernel/run_q.spec

visibility: CPUSCOPE_CV

initial_cv:
    (0, 0, 0, 0)
    (Global, Global, Global, Global)

props:
    state: FlowState = FlowState.Running
    inited: Bool = False
    curr_proc: Maybe<ProcRef> = Nothing

# Entry
start() -> ():
    requires:
        self.state == FlowState.Running
        self.inited == False
        smp_started.started == False
    actions:
        io.printk()
        let init_ref = proc_allocator.alloc()
        self.publish_init(init_ref)
        self.inited = True

        # bp will never be preempted.
        Preemption.disable()
        # marker: cpu competitors will appear.
        RemoteCpus.enable()
        # marker: local task competitors will appear.
        LocalMultiTasks.enable()

        # notify other aps
        smp_started.notify()

        ()
    ensures:
        self.state == FlowState.Running
        self.inited == True
        smp_started.started == True
        init_proc.ref == init_ref
    nexthop: sched_loop()

publish_init(init_ref: Maybe<ProcRef>) -> ():
    requires:
        match(init_ref, Just(ref))
    actions:
        init_proc.init_once(ref)
        run_q.put(ref)
    ensures:
        init_proc.ref == Just(ref)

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
