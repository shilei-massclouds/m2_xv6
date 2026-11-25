import ../flows/proc_flow.spec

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
