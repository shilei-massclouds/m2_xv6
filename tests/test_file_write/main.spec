import ../../origins/file/write/verify.spec
import ../../origins/file/write/worker1.spec
import ../../origins/file/write/worker2.spec

file_write:
    entry: verify.start()
    derivation_order: 2
    flows:
        worker1.run: verify.start
        worker2.run: verify.start
        verify.check: worker1.run, worker2.run
    expect_result: Ok || Err("verify.check: branch 0 ensures failed") || Err("SpinLock inode[0] is already held")
