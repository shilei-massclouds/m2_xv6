instance: dynamic

types:
    enum TrapCause = CAUSE_ECALL_U = 8 | CAUSE_LOAD_PAGE_FAULT = 13 | CAUSE_STORE_PAGE_FAULT = 15

    struct TrapFrame:
        a0: Int = 0
        a1: Int = 0
        a2: Int = 0
        a3: Int = 0
        a4: Int = 0
        a5: Int = 0
        a6: Int = 0
        a7: Int = 0
        scause: Int = 0

props:
