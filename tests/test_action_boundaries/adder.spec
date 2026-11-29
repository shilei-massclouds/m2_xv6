props:
    value: Int = 0
    writes: Int = 0

query get() -> Int:
    requires:
    actions:
        self.value
    ensures:

add_one(before: Int) -> Int:
    requires:
        CV == (-2, -1, -1, -1)
    actions:
        self.value = before + 1
        self.writes = self.writes + 1
    ensures:

check() -> ():
    requires:
        CV == (-1, -1, -1, -1)
    actions:
        ()
    ensures:
        self.value == self.writes
