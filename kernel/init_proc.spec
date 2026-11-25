import proc_allocator.spec

props:
    ref: Maybe<ProcRef> = Nothing

init_once(ref: ProcRef) -> ():
    requires:
        self.ref == Nothing
        ref == 0
        proc_allocator.get(ref) /= Nothing
    actions:
        self.ref = Just(ref)
        ()
    ensures:
        self.ref == Just(ref)
