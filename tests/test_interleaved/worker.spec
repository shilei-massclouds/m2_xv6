import transfer.spec

visibility: CPUSCOPE_CV

initial_cv:
    (0, 0, 1, 1)
    (Global, Global, Nothing, Nothing)

props:
    received: Int = 0

start(value: Int) -> Int:
    requires:
        CV == (0, 0, 1, 1)
        value == 12
        transfer.visits == 1 || transfer.visits == 2
    actions:
        self.received = value
    ensures:
        self.received == 12
    nexthop: finish(23)

finish(value: Int) -> ():
    requires:
        CV == (0, 0, 1, 1)
        value == 23
        self.received == 12
        transfer.visits == 1 || transfer.visits == 2
    actions:
        LocalIrq.enable()
        ()
    ensures:
        CV == (1, 0, 1, 1)
