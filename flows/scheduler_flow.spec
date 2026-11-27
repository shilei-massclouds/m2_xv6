import proc.spec
import ../kernel/proc_allocator.spec
import ../kernel/run_q.spec

instance: abstract

props:
    state: FlowState = FlowState.Running
    inited: Bool = False
    curr_proc: Maybe<ProcRef> = Nothing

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
