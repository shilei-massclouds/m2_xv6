import adder.spec
import race_flow.spec

initial_cv:
    (0, 0, 0, 0)
    (Global, Global, Global, Global)

props:
    finished: Bool = False

start() -> ():
    requires:
        adder.get() == 0
    actions:
        ()
    ensures:
    nexthop: read()

read() -> Int:
    requires:
    actions:
        let before = adder.get()
        before
    ensures:
    nexthop: write(before)

write(before: Int) -> ():
    requires:
    actions:
        adder.add_one(before)
        self.finished = True
        ()
    ensures:
    nexthop: wait_all()

wait_all() -> ():
    requires:
        self.finished == True
        race_flow.finished == True
    actions:
    ensures:
        adder.get() == 2

    requires:
    actions:
    ensures:
    nexthop: wait_all()
