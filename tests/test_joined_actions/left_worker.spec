import trace.spec

initial_cv:
    (0, 0, 0, 0)
    (Global, Global, Global, Global)

props:

run() -> ():
    requires:
    actions:
        trace.record(1)
        trace.record(1)
        ()
    ensures:
