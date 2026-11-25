import ../kernel/io.spec
import ../kernel/smp_started.spec
import ../kernel/proc_flow.spec
import ../kernel/run_q.spec

visibility: CPUSCOPE_CV

props:
    state: FlowState = FlowState.Running
    inited: Bool = False

start() -> ():
    requires:
        self.state == FlowState.Running
        self.inited == False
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
        self.inited = True
        ()
    ensures:
        self.state == FlowState.Running
        self.inited == True
        smp_started.started == True

sched_loop() -> ():
    requires:
        self.state == FlowState.Running
        self.inited == True
    actions:
        next = run_q.pick()
        self.switch_to(next)
    ensures:
        self.state == FlowState.WFI || self.state == FlowState.Running || self.state == FlowState.Switched

switch_to(next: Maybe<ProcFlow>) -> ():
    requires:
        match(next, Nothing)
        self.state == FlowState.Running
    actions:
        self.state = FlowState.WFI
        ()
    ensures:
        self.state == FlowState.WFI

    requires:
        match(next, Just(flow))
        self.state == FlowState.Running
    actions:
        # TODO: update the selected process state.
        self.state = FlowState.Switched
        ()
    ensures:
        self.state == FlowState.Switched
