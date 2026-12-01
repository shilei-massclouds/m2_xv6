import flow_a.spec
import flow_b.spec
import probe.spec

isolated_current:
    entry: flow_a.start()
    derivation_order: 2
    flows:
        flow_b.run: flow_a.start
    expect_result: Ok

missing_current_read:
    entry: probe.read()
    expect_result: Err("current.tf is unavailable in EntryFlow")

missing_current_write:
    entry: probe.write()
    expect_result: Err("current.tf is unavailable in EntryFlow")
