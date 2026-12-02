import file.spec
import inode_table.spec

types:
    type FileRef = Int

guards:
    GuardSpinLock(self)

props:
    table: [Maybe<File>] = replicate 100 Nothing

alloc(inode: InodeRef) -> FileRef:
    requires:
        match(elemIndex(Nothing, self.table), Just(ref))
    actions:
        self.table[ref] = Just(File(inode, 0, ""))
        ref
    ensures:
        self.table[ref] == Just(File(inode, 0, ""))
