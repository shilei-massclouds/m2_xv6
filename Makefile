.PHONY: all run test test-suite clean
.DEFAULT_GOAL := all

ENTRY_SPEC ?= main.spec
BUILD_DIR ?= build
TRANSLATOR := translator/translate.py
TRANSLATOR_SOURCES := $(wildcard translator/*.py)
TEMPLATE_DIR := translator/templates
TEMPLATES := $(wildcard $(TEMPLATE_DIR)/*.hs.tmpl)
MAIN_DIR := $(BUILD_DIR)/main
BIN_DIR := $(BUILD_DIR)/bin
FRAMEWORK_DIR := $(BUILD_DIR)/framework
FRAMEWORK_MODULES := $(addprefix $(FRAMEWORK_DIR)/,operation_hooks.hs Runtime/Contention.hs Runtime/List.hs Runtime/Result.hs Runtime/SyncPrimitives.hs)

ifneq ($(filter-out clean test,$(or $(MAKECMDGOALS),all)),)
include $(BUILD_DIR)/specs.mk
endif

MAIN_MODULES := $(addprefix $(MAIN_DIR)/,gv.hs $(OBJECT_MODULES))
ENTRY_MODULES := $(foreach order,$(PROGRAM_ORDERS),$(addprefix $(MAIN_DIR)/entries$(order)/,$(addsuffix .hs,$(PROGRAMS$(order)))))
PROGRAM_BINARIES := $(addprefix $(BIN_DIR)/,$(foreach order,$(PROGRAM_ORDERS),$(PROGRAMS$(order))))

all: $(PROGRAM_BINARIES)

$(BUILD_DIR)/specs.mk: $(ENTRY_SPEC) $(IMPORTED_SPECS) $(TRANSLATOR_SOURCES) Makefile
	@mkdir -p $(@D)
	@python3 -B $(TRANSLATOR) --make-deps $< $@

$(MAIN_MODULES) $(ENTRY_MODULES) &: $(BUILD_DIR)/specs.mk $(TEMPLATE_DIR) $(TEMPLATES)
	@python3 -B $(TRANSLATOR) --project $(ENTRY_SPEC) $(MAIN_DIR)

$(FRAMEWORK_MODULES): $(FRAMEWORK_DIR)/%.hs: $(TEMPLATE_DIR)/runtime/%.hs.tmpl
	@mkdir -p $(@D)
	@cp $< $@

define build_program
	@mkdir -p $(@D)
	@ghc --make -outputdir $(BUILD_DIR)/ghc/$* -o $@ $^
	@touch $@
endef

define build_order
$(addprefix $(BIN_DIR)/,$(PROGRAMS$(1))): $(BIN_DIR)/%: $(MAIN_DIR)/entries$(1)/%.hs $(MAIN_MODULES) $(FRAMEWORK_MODULES)
	$$(build_program)
endef

$(foreach order,$(PROGRAM_ORDERS),$(eval $(call build_order,$(order))))

run: all
	@separator=; \
	for program in $(PROGRAM_BINARIES); do \
	    program_name=$${program##*/}; \
	    printf '%b[ RUN  ] %s\n' "$$separator" "$$program_name"; \
	    if "$$program"; then \
	        printf '[ OK   ] %s\n' "$$program_name"; \
	    else \
	        status=$$?; \
	        printf '[ FAIL ] %s (exit %s)\n' "$$program_name" "$$status" >&2; \
	        exit "$$status"; \
	    fi; \
	    separator='\n'; \
	done

test-suite: all
	@for program in $(PROGRAM_BINARIES); do \
	    test_name=$${program##*/}; \
	    printf '\n[ RUN  ] %s\n' "$$test_name"; \
	    if "$$program"; then \
	        printf '[ PASS ] %s\n' "$$test_name"; \
	    else \
	        status=$$?; \
	        printf '[ FAIL ] %s\n' "$$test_name" >&2; \
	        exit "$$status"; \
	    fi; \
	done

test:
	@set -e; \
	for entry in tests/*/main.spec; do \
	    if [ ! -f "$$entry" ]; then \
	        printf '%s\n' 'No test entry specifications found' >&2; \
	        exit 1; \
	    fi; \
	    printf '\nRunning %s\n' "$$entry"; \
	    $(MAKE) --no-print-directory ENTRY_SPEC="$$entry" BUILD_DIR="$(BUILD_DIR)/$${entry%/main.spec}" test-suite; \
	done; \
	printf '\nAll tests passed!\n'

clean:
	@rm -rf build
