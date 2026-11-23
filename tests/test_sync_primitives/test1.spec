props:

start() -> ():
    requires:
    actions:
        LocalIrq.enable()
        test1.check()
    ensures:

check() -> ():
    requires:
    actions:
        ()
    ensures:
