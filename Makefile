.PHONY: all run clean

all: build/hello

obj0.hs: obj0.spec translate.py
	@python3 translate.py $< $@

build/hello: main.hs obj0.hs
	@mkdir -p build
	@ghc --make -outputdir build -o $@ $^
	@touch $@

run: build/hello
	@./$<

clean:
	@rm -rf build
