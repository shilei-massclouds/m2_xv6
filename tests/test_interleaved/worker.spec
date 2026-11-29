import transfer.spec

visibility: CPUSCOPE_CV

initial_cv:
    (0, 0, 1, 1)
    (Global, Global, Nothing, Nothing)

props:
    received: Int = 0
    finished_at: Int = 0
    resumed_at: Int = 0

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
        self.finished_at == visited
        transfer.visits >= self.finished_at
    nexthop: resume(34)

resume(value: Int) -> ():
    visibility: TASKPRIVATE_CV
    requires:
        CV == (1, -1, 1, 1)
        value == 34
        self.finished_at >= 1
        let visited = transfer.visits
        visited >= self.finished_at
    actions:
        LocalIrq.disable()
        self.resumed_at = visited
        ()
    ensures:
        CV == (0, -1, 1, 1)
        self.resumed_at == visited
        transfer.visits >= self.resumed_at
    nexthop: done(45)

done(value: Int) -> ():
    requires:
        CV == (0, -1, 1, 1)
        value == 45
        self.resumed_at >= self.finished_at
        transfer.visits >= self.resumed_at
    actions:
        ()
    ensures:
        CV == (0, -1, 1, 1)
