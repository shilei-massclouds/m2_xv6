props:
    selected: Int = 0

choose(choice: Int) -> Int:
    guards:
        GuardSmpAtomic(self)

    requires:
        choice == 1
    actions:
        self.selected = choice
    ensures:
        self.selected == 1
    nexthop: first()

    requires:
        choice == 2
    actions:
        self.selected = choice
    ensures:
        self.selected == 2
    nexthop: second()

    requires:
        choice == 0
    actions:
        choice
    ensures:

    requires:
        choice == 3
    actions:
        choice
    ensures:
        False
    nexthop: first()

first() -> ():
    requires:
        CV == (0, 0, 0, 0)
        self.selected == 1
    actions:
        self.reached_first()
    ensures:

second() -> ():
    requires:
        CV == (0, 0, 0, 0)
        self.selected == 2
    actions:
        self.reached_second()
    ensures:

reached_first() -> ():
    requires:
        False
    actions:
        ()
    ensures:

reached_second() -> ():
    requires:
        False
    actions:
        ()
    ensures:

call_once() -> ():
    requires:
    actions:
        let selected = self.choose(1)
        ()
    ensures:
        selected == 1

cycle_first() -> ():
    requires:
        self.selected == 0
    actions:
        self.selected = 1
        ()
    ensures:
    nexthop: cycle_second()

    requires:
        self.selected == 3
    actions:
        ()
    ensures:

cycle_second() -> ():
    requires:
        self.selected == 1
    actions:
        self.selected = 2
        ()
    ensures:
    nexthop: cycle_third()

cycle_third() -> ():
    requires:
        self.selected == 2
    actions:
        self.selected = 3
        ()
    ensures:
    nexthop: cycle_first()


call_with_breakhop() -> ():
    requires:
        let before = self.selected
    actions:
        let value = self.retry(0)
        ()
    ensures:
        before == 0
        value == 42
        self.selected == 42

retry(value: Int) -> Int:
    requires:
        value == 0
    actions:
        value
    ensures:
        self.selected == 0
    breakhop: retry(42)

    requires:
        value == 42
    actions:
        self.selected = value
    ensures:
        self.selected == 42
