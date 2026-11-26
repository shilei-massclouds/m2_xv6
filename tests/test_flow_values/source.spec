types:
    struct Frame:
        a0: Int = 0
        a7: Int = 0

props:

left() -> ():
    requires:
    actions:
        let tf = Frame()
        ()
    ensures:
    nexthop: self.finish_left(tf)

finish_left(tf: Frame) -> Frame:
    requires:
        tf.a0 == 0
        tf.a7 == 0
    actions:
        Frame(19, 3)
    ensures:

right() -> ():
    requires:
    actions:
        let tf = Frame(42, 7)
        ()
    ensures:
    nexthop: self.finish_right(tf)

finish_right(tf: Frame) -> Frame:
    requires:
        tf.a0 == 42
        tf.a7 == 7
    actions:
        tf
    ensures:

check(code: Int) -> ():
    requires:
        code == 22 || code == 49
    actions:
        ()
    ensures:
