import transfer.spec

visibility: CPUSCOPE_CV

initial_cv:
    (0, 0, 1, 1)
    (Global, Global, Nothing, Nothing)

props:
    received: Int = 0
    finished_at: Int = 0

start(value: Int) -> Int:
    requires:
        CV == (0, 0, 1, 1)
        value == 12
        transfer.visits >= 1 && transfer.visits <= 3
    actions:
        Preemption.disable()
        self.received = value
    ensures:
        CV == (0, -1, 1, 1)
        self.received == 12
    nexthop: finish(23)

finish(value: Int) -> ():
    requires:
        CV == (0, -1, 1, 1)
        value == 23
        self.received == 12
        let visited = transfer.visits
        visited >= 1 && visited <= 3
    actions:
        LocalIrq.enable()
        self.finished_at = visited
        ()
    ensures:
        CV == (1, -1, 1, 1)
        self.finished_at == transfer.visits
