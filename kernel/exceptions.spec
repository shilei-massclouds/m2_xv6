
handle(tf: TrapFrame) -> Int:
    requires:
        tf.scause == CAUSE_STORE_PAGE_FAULT
    actions:
        page_fault.handle_store(tf)
    ensures:

    requires:
        tf.scause == CAUSE_LOAD_PAGE_FAULT
    actions:
        page_fault.handle_load(tf)
    ensures:
