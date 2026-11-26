import source.spec

props:

start() -> ():
    requires:
    actions:
        ()
    ensures:

read(tf: Frame) -> Int:
    requires:
        (tf.a0 == 19 && tf.a7 == 3) || (tf.a0 == 42 && tf.a7 == 7)
    actions:
        tf.a0 + tf.a7
    ensures:
