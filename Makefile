.PHONY: all run clean

SPECS := $(wildcard *.spec)
OBJECT_MODULES := $(SPECS:.spec=.hs)

all: build/hello

gv.hs: $(SPECS) translate.py Makefile
	@python3 translate.py --global $(SPECS) $@

%.hs: %.spec translate.py
	@python3 translate.py $< $@

build/hello: main.hs gv.hs operation_hooks.hs Runtime/Contention.hs Runtime/SyncPrimitives.hs $(OBJECT_MODULES)
	@mkdir -p build
	@ghc --make -outputdir build -o $@ $^
	@touch $@

run: build/hello
	@./$<

clean:
	@rm -rf build
