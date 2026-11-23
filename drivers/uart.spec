props:
    count: Int = 0

putc_sync() -> ():
    protected_by:
        io

    requires:
    actions:
        self.count = self.count + 1
        ()
    ensures:
