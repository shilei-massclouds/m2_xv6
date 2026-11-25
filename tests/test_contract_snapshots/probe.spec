import flag.spec

props:

check(expected_before: Bool, expected_after: Bool) -> ():
    requires:
        flag.started == expected_before
    actions:
        flag.start()
    ensures:
        flag.started == expected_after

verify_started() -> Bool:
    requires:
        flag.started == True
    actions:
        True
    ensures:
