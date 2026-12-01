import open_cases.spec
import other_flow.spec

opens_created_and_existing_file:
    entry: open_cases.check_open()
    expect_result: Ok

spin_lock_updates_and_restores_cv:
    entry: open_cases.check_spin_lock()
    expect_result: Ok

sleep_lock_checks_owner:
    entry: open_cases.hold_inode()
    flows:
        other_flow.release_inode: open_cases.hold_inode
    expect_result: Err("SleepLock InodeRef[0] is not held by ObjectFlow \"other_flow\"")

sleep_lock_checks_contention:
    entry: open_cases.hold_inode()
    flows:
        other_flow.acquire_inode: open_cases.hold_inode
    expect_result: Err("SleepLock InodeRef[0] is already held by ObjectFlow \"open_cases\"")
