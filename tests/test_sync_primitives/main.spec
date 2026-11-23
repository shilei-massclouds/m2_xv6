import test0.spec
import test1.spec

test0:
    contention_vector: zeroCV
    entry: test0.start()
    expect_result: Ok

test1:
    contention_vector: zeroCV
    entry: test1.start()
    expect_result: Err("test1.check: contention invariant violated, CV=(1,0,0,0)")
