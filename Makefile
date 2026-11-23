.PHONY: all run clean
.DEFAULT_GOAL := all

ifneq ($(MAKECMDGOALS),clean)
include build/specs.mk
endif

all: build/hello

build/specs.mk: main.spec $(IMPORTED_SPECS) translate.py Makefile
	@mkdir -p $(@D)
	@python3 translate.py --make-deps $< $@

main.hs gv.hs $(OBJECT_MODULES) &: build/specs.mk
	@python3 translate.py --project main.spec

build/hello: main.hs gv.hs operation_hooks.hs Runtime/Contention.hs Runtime/SyncPrimitives.hs $(OBJECT_MODULES)
	@mkdir -p build
	@ghc --make -outputdir build -o $@ $^
	@touch $@

run: build/hello
	@./$<

clean:
	@rm -rf build
