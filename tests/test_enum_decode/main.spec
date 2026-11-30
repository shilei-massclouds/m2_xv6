import enum_cases.spec

decode_enum_values:
    entry: enum_cases.check()
    expect_result: Ok

reject_invalid_syscall:
    entry: enum_cases.invalid_syscall()
    expect_result: Err("SyscallNr.decode: invalid code 14")

reject_unused_decode:
    entry: enum_cases.invalid_action()
    expect_result: Err("Mode.decode: invalid code 2")
