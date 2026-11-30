import source.spec
import sink.spec

pass_values_from_either_predecessor:
    entry: sink.start()
    flows:
        source.left: sink.start
        source.right: sink.start
        sink.read: source.finish_left || source.finish_right
        source.check: sink.read
    expect_result: Ok

update_struct_values:
    entry: sink.check_updates()
    expect_result: Ok
