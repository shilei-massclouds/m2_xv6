import proc_allocator.spec
import ../flows/proc.spec

guards:
    GuardSpinLock(self)

props:
    queue: [ProcRef] = []

pick() -> Maybe<ProcRef>:
    requires:
        match(self.queue, [])
    actions:
        Nothing
    ensures:
        length(self.queue) == 0

    requires:
        match(self.queue, (x:xs))
    actions:
        self.queue = xs
        Just(x)
    ensures:
        self.queue == xs

put(ref: ProcRef) -> ():
    requires:
        let old_queue = self.queue
        proc_allocator.get_state(ref) == Just(FlowState.Creating)
    actions:
        proc_allocator.set_state(ref, FlowState.Creating, FlowState.Runnable)
        self.queue = self.queue ++ [ref]
        ()
    ensures:
        self.queue == old_queue ++ [ref]
        proc_allocator.get_state(ref) == Just(FlowState.Runnable)
