import probe.spec

initial_current:
    tf: Frame = Frame()

props:

start() -> ():
    requires:
        current.tf.a0 == 0
    actions:
        current.tf = current.tf.update(a0=1)
        ()
    ensures:
    nexthop: resume()

resume() -> ():
    requires:
        let tf = current.tf
        tf.a0 == 1
    actions:
        probe.advance(current.tf.a0, 2)
    ensures:
        tf.a0 == 1
        current.tf.a0 == 2
