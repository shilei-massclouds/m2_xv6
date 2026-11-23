import obj2.spec

props:

op0(arg: Int) -> String:
    guards:
        GuardSpinLock(self)

    requires:
        arg == 0
    actions:
        obj2.op0(arg)
    ensures:
        arg == 0
