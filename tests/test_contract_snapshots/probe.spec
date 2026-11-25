import flag.spec

props:

check(expected_before: Bool, expected_after: Bool) -> ():
    requires:
        let was_started = flag.started
        was_started == expected_before
    actions:
        flag.start()
    ensures:
        let now_started = flag.started
        was_started == expected_before
        now_started == expected_after

verify_started() -> Bool:
    requires:
        flag.started == True
    actions:
        True
    ensures:
