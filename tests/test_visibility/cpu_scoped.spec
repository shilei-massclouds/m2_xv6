import method_scoped.spec

visibility: CPUSCOPE_CV

props:

observe_remote() -> ():
    requires:
        CV == (0, 0, 1, 1)
    actions:
        ()
    ensures:
        CV == (0, 0, 1, 1)

force_full_scope() -> ():
    visibility: FULLSCOPE_CV
    requires:
    actions:
        ()
    ensures:

call_default() -> ():
    requires:
    actions:
        method_scoped.default_scope()
    ensures:

check() -> ():
    requires:
    actions:
        ()
    ensures:
