
handle(tf: TrapFrame) -> Int:
    requires:
        tf.a7 == SYS_OPEN
    actions:
        sys_file.open(tf)
    ensures:
