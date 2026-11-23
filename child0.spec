props:
    name: String = "initial"
    value: Int = 0

op0(arg: Int) -> String:
    guards:
        GuardSpinLock(self)

    requires:
        arg == 0 && self.value == 0
    actions:
        self.value = self.value + 1
        self.name
    ensures:
        arg == 0 && self.value == 1

    requires:
        arg == 0 && self.value > 0
    actions:
        self.value = self.value - 1
        show(arg)
    ensures:
        arg == 0
