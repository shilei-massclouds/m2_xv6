.PHONY: all run clean
.DEFAULT_GOAL := all

TRANSLATOR := translator/translate.py
TEMPLATE_DIR := translator/templates
TEMPLATES := $(wildcard $(TEMPLATE_DIR)/*.hs.tmpl)

ifneq ($(MAKECMDGOALS),clean)
include build/specs.mk
endif

all: build/hello

build/specs.mk: main.spec $(IMPORTED_SPECS) $(TRANSLATOR) Makefile
	@mkdir -p $(@D)
	@python3 $(TRANSLATOR) --make-deps $< $@

main.hs gv.hs $(OBJECT_MODULES) &: build/specs.mk $(TEMPLATE_DIR) $(TEMPLATES)
	@python3 $(TRANSLATOR) --project main.spec

build/hello: main.hs gv.hs operation_hooks.hs Runtime/Contention.hs Runtime/SyncPrimitives.hs $(OBJECT_MODULES)
	@mkdir -p build
	@ghc --make -outputdir build -o $@ $^
	@touch $@

run: build/hello
	@./$<

clean:
	@rm -rf build
