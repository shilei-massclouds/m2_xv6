import adder.spec

initial_cv:
    (0, 0, 0, 0)
    (Global, Global, Global, Global)

props:
    finished: Bool = False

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
