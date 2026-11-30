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

check_updates() -> ():
    requires:
    actions:
        let original = source.frame()
        let swapped = original.update(a0=original.a7, a7=original.a0)
        let next = swapped.update(a7=11)
        let marker = Marker()
        let renamed = marker.update(tag="ready, a0=0", a0=24)
        ()
    ensures:
        original.a0 == 5 && original.a7 == 7
        swapped.a0 == 7 && swapped.a7 == 5
        next.a0 == 7 && next.a7 == 11
        marker.a0 == 0 && marker.tag == "original"
        renamed.a0 == 24 && renamed.tag == "ready, a0=0"
