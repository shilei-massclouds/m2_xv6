import flows/bp.spec
import flows/ap.spec

main:
    contention_vector: zeroCV
    entry: bp.start()
    flows:
        ap.start_wait: bp.start
