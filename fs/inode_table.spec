types:
    type InodeRef = Int

    struct Inode:
        links: Int = 1

guards:
    GuardSpinLock(self)

props:
    # Slot 0 represents the single path in this model.
    table: [Maybe<Inode>] = [Nothing]

create() -> InodeRef:
    requires:
        self.table[0] == Nothing
    actions:
        self.table[0] = Just(Inode())
        0
    ensures:
        self.table[0] == Just(Inode())

    requires:
        self.table[0] /= Nothing
    actions:
        0
    ensures:

namei() -> InodeRef:
    requires:
        self.table[0] /= Nothing
    actions:
        0
    ensures:
