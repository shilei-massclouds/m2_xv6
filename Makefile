.PHONY: all run test clean
.DEFAULT_GOAL := all

ENTRY_SPEC ?= main.spec
BUILD_DIR ?= build
TRANSLATOR := translator/translate.py
TEMPLATE_DIR := translator/templates
TEMPLATES := $(wildcard $(TEMPLATE_DIR)/*.hs.tmpl)
MAIN_DIR := $(BUILD_DIR)/main
FRAMEWORK_DIR := $(BUILD_DIR)/framework
FRAMEWORK_MODULES := $(addprefix $(FRAMEWORK_DIR)/,operation_hooks.hs Runtime/Contention.hs Runtime/SyncPrimitives.hs)

ifneq ($(filter-out clean test,$(or $(MAKECMDGOALS),all)),)
include $(BUILD_DIR)/specs.mk
endif

MAIN_MODULES := $(addprefix $(MAIN_DIR)/,main.hs gv.hs $(OBJECT_MODULES))

all: $(BUILD_DIR)/hello

$(BUILD_DIR)/specs.mk: $(ENTRY_SPEC) $(IMPORTED_SPECS) $(TRANSLATOR) Makefile
	@mkdir -p $(@D)
	@python3 $(TRANSLATOR) --make-deps $< $@

$(MAIN_MODULES) &: $(BUILD_DIR)/specs.mk $(TEMPLATE_DIR) $(TEMPLATES)
	@python3 $(TRANSLATOR) --project $(ENTRY_SPEC) $(MAIN_DIR)

$(FRAMEWORK_MODULES): $(FRAMEWORK_DIR)/%.hs: $(TEMPLATE_DIR)/runtime/%.hs.tmpl
	@mkdir -p $(@D)
	@cp $< $@

$(BUILD_DIR)/hello: $(MAIN_MODULES) $(FRAMEWORK_MODULES)
	@ghc --make -outputdir $(BUILD_DIR) -o $@ $^
	@touch $@

run: $(BUILD_DIR)/hello
	@$<

test:
	@set -e; \
	for entry in tests/*/main.spec; do \
	    if [ ! -f "$$entry" ]; then \
	        printf '%s\n' 'No test entry specifications found' >&2; \
	        exit 1; \
	    fi; \
	    printf 'Running %s\n' "$$entry"; \
	    $(MAKE) --no-print-directory ENTRY_SPEC="$$entry" BUILD_DIR="$(BUILD_DIR)/$${entry%/main.spec}" run; \
	done

clean:
	@rm -rf build
