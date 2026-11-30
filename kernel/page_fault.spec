
handle_store(tf: TrapFrame) -> Int:
    requires:
        tf.scause == CAUSE_STORE_PAGE_FAULT
    actions:
        0
    ensures:

handle_load(tf: TrapFrame) -> Int:
    requires:
        tf.scause == CAUSE_LOAD_PAGE_FAULT
    actions:
        0
    ensures:
