import adder.spec

initial_cv:
    (0, 0, 0, 0)
    (Global, Global, Global, Global)

start() -> ():
    requires:
        adder.get() == 0
    actions:
    ensures:
    nexthop: run()

run() -> ():
    requires:
    actions:
        let ret = adder.get()
        adder.add_one(ret)
    ensures:
    nexthop: wait_and_check()

wait_and_check() -> ():
    requires:
        race.is_finished() == True
    actions:
    ensures:
        adder.get() == 2

    requires:
        race.is_finished() == False
    actions:
    ensures:
    nexthop: wait_and_check()
