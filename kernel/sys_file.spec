import syscall_abi.spec
import trap_abi.spec

types:
    # Todo: define Inode type

props:

open() -> Int:
    visibility: TASKPRIVATE_CV

    requires:
        let omode = current.tf.a1
        (omode & O_CREATE) != 0
    actions:
        let inode = self.create()
        let f = file.alloc(inode)
        let fd = self.alloc_fd(f)
        SpinLock(inode).release()
        fd
    ensures:

    requires:
        let omode = current.tf.a1
        (omode & O_CREATE) == 0
    actions:
        let inode = self.namei()
        SpinLock(inode).acquire()
        let f = file.alloc(inode)
        let fd = self.alloc_fd(f)
        SpinLock(inode).release()
        fd
    ensures:

create() -> Inode:
    requires:
    actions:
        let inode = Inode()
        inode
    ensures

namei() -> Inode:
    requires:
    actions:
        let inode = Inode()
        inode
    ensures

alloc_fd(f: File) -> Int:
    requires:
    actions:
        0
    ensures
