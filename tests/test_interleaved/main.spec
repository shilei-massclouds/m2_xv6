import transfer.spec
import worker.spec

share_state_and_keep_arguments:
    entry: transfer.prepare()
    derivation_order: 3
    flows:
        worker.start: transfer.start
    expect_result: Ok
