import ../kernel/io.spec
import ../kernel/smp_started.spec
import ../kernel/proc_allocator.spec
import ../kernel/init_proc.spec
import ../kernel/run_q.spec

extends scheduler_flow.spec

visibility: CPUSCOPE_CV

initial_cv:
    (0, 0, 0, 0)
    (Global, Global, Global, Global)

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
