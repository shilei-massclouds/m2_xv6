props:

cpu_scope() -> ():
    visibility: CPUSCOPE_CV
    requires:
        CV == (0, 0, 1, 1)
    actions:
        ()
    ensures:

task_private_scope() -> ():
    visibility: TASKPRIVATE_CV
    requires:
        CV == (1, 1, 1, 1)
    actions:
        ()
    ensures:
        CV == (1, 1, 1, 1)

default_scope() -> ():
    requires:
    actions:
        ()
    ensures:
