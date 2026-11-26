initial_cv:
    (0, 0, 0, 0)
    (Global, Global, Global, Global)

props:

start() -> ():
    requires:
        CV == (0, 0, 0, 0)
    actions:
        LocalIrq.disable()
        ()
    ensures:
        CV == (-1, 0, 0, 0)

check_caller_cv() -> ():
    visibility: CPUSCOPE_CV
    requires:
        CV == (0, -1, 1, 1)
    actions:
        ()
    ensures:

resume() -> ():
    requires:
        CV == (-1, 0, 0, 0)
    actions:
        ()
    ensures:
