guards:
    GuardSmpAtomic(self)

props:
    first: Bool = True

check_and_off() -> Bool:
    requires:
        let old = self.first
    actions:
        self.first = False
        old
    ensures:
        self.first == False
