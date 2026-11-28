initial_cv:
    (0, 0, 0, 0)
    (Global, Global, Global, Global)

props:
    finished: Bool = False

run() -> Int:
    requires:
    actions:
        let ret = adder.get()
        adder.add_one(ret)
        self.finished = True
    ensures:

is_finished() -> Bool:
    self.finished
