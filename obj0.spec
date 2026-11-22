props:
    name: String
    value: Int

op0(arg):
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
        return arg.toString()
    ensures:
        arg == 0
