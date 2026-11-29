import base_flow.spec
import race_flow.spec

increment:
    entry: base_flow.start()
    derivation_order: 2
    flows:
        race_flow.increment: base_flow.start
    expect_result: Ok || Err("adder.check: branch 0 ensures failed")
