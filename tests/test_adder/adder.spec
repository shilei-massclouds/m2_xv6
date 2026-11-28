
props:
    value: Int = 0

get() -> Int:
    requires:
    actions:
        self.value
    ensures:

add_one(v: Int) -> ():
    requires:
    actions:
        self.value = v + 1
    ensures:
