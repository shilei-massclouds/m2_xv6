import ../../fs/file.spec
import ../../fs/file_table.spec
import ../../fs/inode_table.spec
import ../../kernel/sys_file.spec
import ../../kernel/syscall_abi.spec
import ../../kernel/trap_abi.spec

initial_current:
    tf: TrapFrame = TrapFrame()
    ofile: [Maybe<FileRef>] = replicate 16 Nothing

props:

check_open() -> ():
    requires:
        inode_table.table[0] == Nothing
    actions:
        current.tf = current.tf.update(a1=OpenFlag.O_CREATE.code + OpenFlag.O_WRONLY.code)
        let created = sys_file.open()
        let inode = inode_table.namei()
        SleepLock.acquire(inode)
        SleepLock.release(inode)
        current.tf = current.tf.update(a1=OpenFlag.O_RDONLY.code)
        let existing = sys_file.open()
        SleepLock.acquire(inode)
        SleepLock.release(inode)
        ()
    ensures:
        created == 0
        existing == 1
        current.ofile[created] == Just(0)
        current.ofile[existing] == Just(1)
        file_table.table[0] == Just(File(inode, zeroLength))
        file_table.table[1] == Just(File(inode, zeroLength))
        CV == (0, 0, 0, 0)

check_inode_allocation() -> ():
    requires:
    actions:
        let first = inode_table.alloc()
        let named = inode_table.create()
        let existing = inode_table.create()
        let found = inode_table.namei()
        let next = inode_table.alloc()
        ()
    ensures:
        first == 0
        named == 1
        existing == named
        found == named
        next == 2
        length(inode_table.table) == 100
        CV == (0, 0, 0, 0)

check_file_content() -> ():
    requires:
    actions:
        let inode = inode_table.create()
        let first = file_table.alloc(inode)
        let second = file_table.alloc(inode)
        let head = StringToken()
        let tail = StringToken()
        file_table[first].write(head)
        file_table[first].write(tail)
        file_table[second].write(head)
        let content = file_table[first].read()
        let suffix = inode_table[inode].read(head.len)
        let eof = inode_table[inode].read(addLength(head.len, tail.len))
        let replacement = StringToken()
        inode_table[inode].write(zeroLength, replacement)
        let overwritten = file_table[second].read()
        ()
    ensures:
        head /= tail
        content == concatTokens([head, tail])
        suffix == tail
        eof == emptyToken
        overwritten /= content
        lengthAtMost(replacement.len, tokenLength(overwritten))
        lengthAtMost(tokenLength(content), tokenLength(overwritten))
        file_table.table[first] == Just(File(inode, addLength(head.len, tail.len)))
        file_table.table[second] == Just(File(inode, head.len))

check_spin_lock() -> ():
    requires:
    actions:
        let inode = inode_table.create()
        LocalIrq.enable()
        SpinLock.acquire(inode)
        self.check_held()
        SpinLock.release(inode)
        ()
    ensures:
        CV == (1, 0, 0, 0)

check_held() -> ():
    visibility: TASKPRIVATE_CV
    requires:
        CV == (0, -1, -1, -1)
    actions:
        ()
    ensures:

hold_inode() -> InodeRef:
    requires:
    actions:
        let inode = inode_table.create()
        SleepLock.acquire(inode)
        inode
    ensures:
        CV == (0, -1, 0, -1)

release_wrong_target() -> ():
    requires:
    actions:
        self.hold_inode()
        SleepLock.release(self)
    ensures:
