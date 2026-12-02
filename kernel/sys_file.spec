import syscall_abi.spec
import trap_abi.spec
import ../fs/file_table.spec
import ../fs/inode_table.spec

props:

open() -> Int:
    visibility: TASKPRIVATE_CV

    requires:
        let omode = current.tf.a1
        (omode & OpenFlag.O_CREATE.code) /= 0
    actions:
        let inode = self.create()
        let f = file_table.alloc(inode)
        let fd = self.alloc_fd(f)
        SleepLock.release(inode)
        fd
    ensures:

    requires:
        let omode = current.tf.a1
        (omode & OpenFlag.O_CREATE.code) == 0
    actions:
        let inode = self.namei()
        SleepLock.acquire(inode)
        let f = file_table.alloc(inode)
        let fd = self.alloc_fd(f)
        SleepLock.release(inode)
        fd
    ensures:

create() -> InodeRef:
    visibility: TASKPRIVATE_CV
    requires:
    actions:
        let inode = inode_table.create()
        SleepLock.acquire(inode)
        inode
    ensures:

namei() -> InodeRef:
    visibility: TASKPRIVATE_CV
    requires:
    actions:
        inode_table.namei()
    ensures:

alloc_fd(f: FileRef) -> Int:
    visibility: TASKPRIVATE_CV
    requires:
        match(elemIndex(Nothing, current.ofile), Just(fd))
    actions:
        current.ofile = replace_at(fd, Just(f), current.ofile)
        fd
    ensures:
        current.ofile[fd] == Just(f)
