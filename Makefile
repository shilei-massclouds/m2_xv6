.PHONY: all run clean
.DEFAULT_GOAL := all

TRANSLATOR := translator/translate.py
TEMPLATE_DIR := translator/templates
TEMPLATES := $(wildcard $(TEMPLATE_DIR)/*.hs.tmpl)
MAIN_DIR := build/main
FRAMEWORK_DIR := build/framework
FRAMEWORK_MODULES := $(addprefix $(FRAMEWORK_DIR)/,operation_hooks.hs Runtime/Contention.hs Runtime/SyncPrimitives.hs)

ifneq ($(MAKECMDGOALS),clean)
include build/specs.mk
endif

MAIN_MODULES := $(addprefix $(MAIN_DIR)/,main.hs gv.hs $(OBJECT_MODULES))

all: build/hello

build/specs.mk: main.spec $(IMPORTED_SPECS) $(TRANSLATOR) Makefile
	@mkdir -p $(@D)
	@python3 $(TRANSLATOR) --make-deps $< $@

$(MAIN_MODULES) &: build/specs.mk $(TEMPLATE_DIR) $(TEMPLATES)
	@python3 $(TRANSLATOR) --project main.spec $(MAIN_DIR)

$(FRAMEWORK_MODULES): $(FRAMEWORK_DIR)/%.hs: $(TEMPLATE_DIR)/runtime/%.hs.tmpl
	@mkdir -p $(@D)
	@cp $< $@

build/hello: $(MAIN_MODULES) $(FRAMEWORK_MODULES)
	@ghc --make -outputdir build -o $@ $^
	@touch $@

run: build/hello
	@./$<

clean:
	@rm -rf build
