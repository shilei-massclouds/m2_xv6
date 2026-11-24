props:
    started: Bool = False

start() -> ():
    requires:
    actions:
        self.started = True
        ()
    ensures:
