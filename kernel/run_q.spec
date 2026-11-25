import ../flows/proc_flow.spec

guards:
    GuardSpinLock(self)

props:
    queue: [ProcFlow] = []

pick() -> Maybe<ProcFlow>:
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

put(proc: ProcFlow) -> ():
    requires:
        let old_queue = self.queue
    actions:
        self.queue = self.queue ++ [proc]
        ()
    ensures:
        self.queue == old_queue ++ [proc]
