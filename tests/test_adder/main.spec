import race_flow.spec
import base_flow.spec

single_racer:
    entry: base_flow.start()
    derivation_order: 3
    flows:
        race_flow.read: base_flow.start
        base_flow.wait_all: race_flow.write
    expect_result: Ok || Err("recursion limit reached before base_flow.wait_all") || Err("base_flow.wait_all: branch 0 ensures failed")
