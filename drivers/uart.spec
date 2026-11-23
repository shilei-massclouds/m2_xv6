props:
    count: Int = 0

putc_sync() -> ():
    requires:
    actions:
        self.count = self.count + 1
        ()
    ensures:
