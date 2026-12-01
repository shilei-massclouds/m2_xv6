instance: dynamic

types:
    enum SyscallNr = SYS_OPEN = 15 | SYS_CLOSE = 21
    enum OpenFlag = O_RDONLY = 0 | O_WRONLY = 1 | O_RDWR = 2 | O_CREATE = 512 | O_TRUNC = 1024

props:
