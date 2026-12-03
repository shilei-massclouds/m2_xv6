.PHONY: all run test test-suite clean
.DEFAULT_GOAL := all

ORIGIN_DIR := $(patsubst ./%,%,$(patsubst %/,%,$(strip $(ORIGIN))))
ENTRY_SPEC ?= $(if $(ORIGIN_DIR),$(ORIGIN_DIR)/)main.spec
BUILD_DIR ?= build$(if $(ORIGIN_DIR),/$(ORIGIN_DIR))
TRANSLATOR := translator/translate.py
TRANSLATOR_SOURCES := $(wildcard translator/*.py)
RUN_PROGRAMS := translator/run_programs.py
TEMPLATE_DIR := translator/templates
TEMPLATES := $(wildcard $(TEMPLATE_DIR)/*.hs.tmpl)
MAIN_DIR := $(BUILD_DIR)/main
RESULTS_MANIFEST := $(MAIN_DIR)/results.json
BIN_DIR := $(BUILD_DIR)/bin
FRAMEWORK_DIR := $(BUILD_DIR)/framework
FRAMEWORK_MODULES := $(addprefix $(FRAMEWORK_DIR)/,operation_hooks.hs Runtime/Contention.hs Runtime/Derivation.hs Runtime/IntToken.hs Runtime/List.hs Runtime/Result.hs Runtime/StringToken.hs Runtime/SyncPrimitives.hs)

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

$(MAIN_MODULES) $(ENTRY_MODULES) $(RESULTS_MANIFEST) &: $(BUILD_DIR)/specs.mk $(TEMPLATE_DIR) $(TEMPLATES)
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

run: all $(RESULTS_MANIFEST)
	@python3 -B $(RUN_PROGRAMS) run "$(RESULTS_MANIFEST)" $(PROGRAM_BINARIES)

test-suite: all $(RESULTS_MANIFEST)
ifneq ($(wildcard $(dir $(ENTRY_SPEC))verify.py),)
	@python3 -B "$(dir $(ENTRY_SPEC))verify.py" $(PROGRAM_BINARIES)
else
	@python3 -B $(RUN_PROGRAMS) test "$(RESULTS_MANIFEST)" $(PROGRAM_BINARIES)
endif

test: export CASE := $(CASE)
test:
	@set -e; \
	case "$$CASE" in \
	    '') set -- tests/*/main.spec ;; \
	    */*|.|..) \
	        printf 'CASE must be a test directory name: %s\n' "$$CASE" >&2; \
	        exit 1 ;; \
	    *) set -- "tests/$$CASE/main.spec" ;; \
	esac; \
	for entry in "$$@"; do \
	    if [ ! -f "$$entry" ]; then \
	        printf 'Test entry specification not found: %s\n' "$$entry" >&2; \
	        exit 1; \
	    fi; \
	    printf '\nRunning %s\n' "$$entry"; \
	    $(MAKE) --no-print-directory ENTRY_SPEC="$$entry" BUILD_DIR="$(BUILD_DIR)/$${entry%/main.spec}" test-suite; \
	done; \
	printf '\nAll tests passed!\n'

clean:
	@rm -rf build
