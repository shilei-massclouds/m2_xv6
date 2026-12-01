import probe.spec

initial_current:
    tf: Frame = Frame(10)

props:

run() -> ():
    requires:
        current.tf.a0 == 10
    actions:
        probe.advance(10, 11)
    ensures:
        current.tf.a0 == 11
