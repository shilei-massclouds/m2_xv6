import early_release_verify.spec

initial_current:

initial_cv:
    (1, 1, 1, 1)
    (Nothing, Nothing, Nothing, Nothing)

visibility: TASKPRIVATE_CV

props:

run(ref: EarlyReleaseFileRef) -> ():
    requires:
        let msg = early_release_verify.msg2
    actions:
        early_release_verify[ref].write(msg)
    ensures:
