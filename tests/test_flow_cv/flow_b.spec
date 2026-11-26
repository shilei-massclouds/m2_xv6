import flow_a.spec

visibility: CPUSCOPE_CV

initial_cv:
	(0, 0, 1, 1)
	(Global, Global, Nothing, Nothing)

props:

start() -> ():
    requires:
        CV == (0, 0, 1, 1)
    actions:
        Preemption.disable()
        flow_a.check_caller_cv()
    ensures:
    nexthop: check_hop()

check_hop() -> ():
    requires:
        CV == (0, -1, 1, 1)
    actions:
        ()
    ensures:
