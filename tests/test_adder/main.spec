import race_flow.spec
import base_flow.spec

single_racer:
    derivation_order: 5
    entery: base.start()
    flows:
        race.run: base.start
    expect_result: Ok
