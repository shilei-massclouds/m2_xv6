visibility: TASKPRIVATE_CV

props:

acquire(ref: String) -> ():
    requires:
        lock_held(ref) == False
    actions:
        LockState.claim(ref)
    ensures:

    requires:
        lock_owned(ref)
    actions:
        LockState.reject_acquire(ref)
    ensures:

    requires:
        lock_held(ref)
    actions:
        ()
    ensures:
    breakhop: acquire(ref)

release(ref: String) -> ():
    requires:
        lock_owned(ref)
    actions:
        LockState.drop(ref)
    ensures:

    requires:
    actions:
        LockState.reject_release(ref)
    ensures:

# A flow can start with self already protected by its initial CV.
release_self(ref: String) -> ():
    requires:
        lock_held(ref)
    actions:
        self.release(ref)
    ensures:

    requires:
    actions:
        LockState.drop_implicit(ref)
    ensures:
