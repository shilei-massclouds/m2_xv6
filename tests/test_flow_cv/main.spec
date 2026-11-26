import flow_a.spec
import flow_b.spec

restores_saved_cv:
    entry: flow_a.start()
    flows:
        flow_b.start: flow_a.start
        flow_a.resume: flow_b.check_hop
    expect_result: Ok
