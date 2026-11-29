import adder.spec

initial_cv:
    (0, 0, 0, 0)
    (Global, Global, Global, Global)

props:

start() -> ():
    requires:
    actions:
        ()
    ensures:
    nexthop: increment()

increment() -> ():
    guards:
        GuardSmpAtomic(self)
    requires:
    actions:
        let before = adder.get()
        LocalIrq.disable()
        adder.add_one(before)
        LocalIrq.enable()
        adder.check()
    ensures:
        CV == (-1, -1, -1, -1)
