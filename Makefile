.PHONY: all run clean

all: build/hello

build/hello: main.hs
	@mkdir -p build
	@ghc -outputdir build -o $@ $<

run: build/hello
	@./$<

clean:
	@rm -rf build
