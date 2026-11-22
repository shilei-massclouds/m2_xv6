props:
    name: String
    value: Int

op0(arg: Int) -> String:
    requires:
        arg == 0 && self.value == 0
    actions:
        self.value = self.value + 1
        return self.name
    ensures:
        arg == 0 && self.value == 1

    requires:
        arg == 0 && self.value > 0
    actions:
        self.value = self.value - 1
        return show(arg)
    ensures:
        arg == 0
