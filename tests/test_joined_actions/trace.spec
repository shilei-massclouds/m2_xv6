initial_cv:
    (0, 0, 0, 0)
    (Global, Global, Global, Global)

props:
    order: [Int] = []

start() -> ():
    requires:
    actions:
        ()
    ensures:

record(value: Int) -> [Int]:
    requires:
    actions:
        self.order = self.order ++ [value]
    ensures:

check() -> ():
    requires:
    actions:
        ()
    ensures:
        self.order == [1, 2, 1, 2, 2]
