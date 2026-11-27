import worker.spec

initial_cv:
    (0, 0, 0, 0)
    (Global, Global, Global, Global)

props:
    visits: Int = 0

prepare() -> ():
    requires:
    actions:
        ()
    ensures:
    nexthop: start(12)

start(initial: Int) -> Int:
    requires:
        self.visits == 0
    actions:
        self.visits = 1
        initial
    ensures:
        self.visits == 1
    nexthop: finish(42)

finish(value: Int) -> ():
    requires:
        CV == (0, 0, 0, 0)
        value == 42
        self.visits == 1
        worker.received == 0 || worker.received == 12
    actions:
        self.visits = self.visits + 1
        ()
    ensures:
        self.visits == 2
    nexthop: done(43)

done(value: Int) -> ():
    requires:
        CV == (0, 0, 0, 0)
        value == 43
        self.visits == 2
    actions:
        self.visits = 3
        ()
    ensures:
        self.visits == 3
