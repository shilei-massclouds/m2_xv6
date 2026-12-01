types:
    struct Frame:
        a0: Int = 0

props:
    calls: Int = 0

advance(old: Int, next: Int) -> ():
    requires:
        current.tf.a0 == old
        let calls = self.calls
    actions:
        current.tf = current.tf.update(a0=next)
        self.calls = self.calls + 1
        ()
    ensures:
        current.tf.a0 == next
        self.calls == calls + 1

read() -> ():
    requires:
    actions:
        current.tf
        ()
    ensures:

write() -> ():
    requires:
    actions:
        current.tf = Frame()
        ()
    ensures:
