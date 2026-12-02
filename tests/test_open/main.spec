import open_cases.spec
import other_flow.spec

opens_created_and_existing_file:
    entry: open_cases.check_open()
    expect_result: Ok

allocates_distinct_inodes_and_resolves_default_path:
    entry: open_cases.check_inode_allocation()
    expect_result: Ok

shares_inode_content_across_file_instances:
    entry: open_cases.check_file_content()
    expect_result: Ok

spin_lock_updates_and_restores_cv:
    entry: open_cases.check_spin_lock()
    expect_result: Ok

sleep_lock_release_requires_current_protection:
    entry: open_cases.hold_inode()
    flows:
        other_flow.release_inode: open_cases.hold_inode
    expect_result: Err("cannot release Target \"InodeRef[0]\" from [Global]")

sleep_lock_updates_each_flow_cv:
    entry: open_cases.hold_inode()
    flows:
        other_flow.acquire_and_release_inode: open_cases.hold_inode
    expect_result: Ok

sleep_lock_release_checks_target:
    entry: open_cases.release_wrong_target()
    expect_result: Err("cannot release Target \"open_cases\" from [Target \"InodeRef[0]\",Global]")
