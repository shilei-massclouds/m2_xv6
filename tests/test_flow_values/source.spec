types:
    struct Frame:
        a0: Int = 0
        a7: Int = 0
    type SavedFrame = Frame
    struct Marker:
        a0: Int = 0
        tag: String = "original"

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
        tf.update(a0=19, a7=tf.a0 + 3)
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

frame() -> SavedFrame:
    requires:
    actions:
        Frame(5, 7)
    ensures:
