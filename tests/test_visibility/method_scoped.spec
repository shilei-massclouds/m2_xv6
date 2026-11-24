props:

cpu_scope() -> ():
    visibility: CPUSCOPE_CV
    requires:
        CV == (0, 0, 1, 1)
    actions:
        ()
    ensures:

default_scope() -> ():
    requires:
    actions:
        ()
    ensures:
