guards:
    GuardSmpAtomic(self)

props:
    started: Bool = False

notify() -> ():
    requires:
        self.started == False
    actions:
        self.started = True
        ()
    ensures:
        self.started == True

query wait() -> Bool:
    requires:
    actions:
        self.started
    ensures:
