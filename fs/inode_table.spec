import inode.spec

types:
    type InodeRef = Int

guards:
    GuardSpinLock(self)

props:
    table: [Maybe<Inode>] = replicate 100 Nothing
    default_inode: Maybe<InodeRef> = Nothing

alloc() -> InodeRef:
    requires:
        match(elemIndex(Nothing, self.table), Just(ref))
    actions:
        self.table[ref] = Just(Inode())
        ref
    ensures:
        self.table[ref] == Just(Inode())

create() -> InodeRef:
    requires:
        match(self.default_inode, Just(ref))
    actions:
        ref
    ensures:

    requires:
        self.default_inode == Nothing
    actions:
        let ref = self.alloc()
        self.default_inode = Just(ref)
        ref
    ensures:
        self.default_inode == Just(ref)

namei() -> InodeRef:
    requires:
        match(self.default_inode, Just(ref))
    actions:
        ref
    ensures:
