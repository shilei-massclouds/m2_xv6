import trace.spec

initial_cv:
    (0, 0, 0, 0)
    (Global, Global, Global, Global)

props:

run() -> ():
    requires:
    actions:
        trace.record(2)
        trace.record(2)
        trace.record(2)
        ()
    ensures:
