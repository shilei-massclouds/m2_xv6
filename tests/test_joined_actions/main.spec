import trace.spec
import left_worker.spec
import right_worker.spec

joined_actions:
    entry: trace.start()
    derivation_order: 5
    flows:
        left_worker.run: trace.start
        right_worker.run: trace.start
        trace.check: left_worker.run && right_worker.run
    expect_result: Ok || Err("condition: self.order == [1, 2, 1, 2, 2]")
