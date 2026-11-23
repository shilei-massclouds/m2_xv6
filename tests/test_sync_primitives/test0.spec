props:

start() -> ():
    requires:
        CV == (0, 0, 0, 0)
    actions:
        LocalIrq.enable()
        ()
    ensures:
        CV == (1, 0, 0, 0)
