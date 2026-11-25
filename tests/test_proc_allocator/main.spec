import allocator_cases.spec

reuse_preserves_snapshots:
    contention_vector: zeroCV
    entry: allocator_cases.reuse()
    expect_result: Ok

full_table_returns_nothing:
    contention_vector: zeroCV
    entry: allocator_cases.full()
    expect_result: Ok

rejects_out_of_bounds_ref:
    contention_vector: zeroCV
    entry: allocator_cases.out_of_bounds()
    expect_result: Err("proc_allocator.get: no matching requires")

rejects_free_of_empty_slot:
    contention_vector: zeroCV
    entry: allocator_cases.free_empty()
    expect_result: Err("proc_allocator.free: no matching requires")

rejects_init_on_empty_slot:
    contention_vector: zeroCV
    entry: allocator_cases.init_empty()
    expect_result: Err("init_proc.init_once: no matching requires")

rejects_free_of_init:
    contention_vector: zeroCV
    entry: allocator_cases.free_init()
    expect_result: Err("proc_allocator.free: no matching requires")

rejects_second_init_registration:
    contention_vector: zeroCV
    entry: allocator_cases.init_twice()
    expect_result: Err("init_proc.init_once: no matching requires")
