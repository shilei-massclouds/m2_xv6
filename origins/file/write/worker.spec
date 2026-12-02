import ../../../fs/file.spec

instance: abstract

props:

run() -> ():
    requires:
    actions:
        file.write()
    ensures:
