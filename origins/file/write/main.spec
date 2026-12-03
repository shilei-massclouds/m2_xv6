import verify.spec
import worker1.spec
import worker2.spec

file_write:
    entry: verify.start()
    derivation_order: 2
    flows:
        worker1.run: verify.start
        worker2.run: verify.start
        verify.check: worker1.run, worker2.run
    expect_result: Ok || Err("verify.check: branch 0 ensures failed") || Err("SpinLock inode[0] is already held")
