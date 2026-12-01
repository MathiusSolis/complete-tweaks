# CompleteTweaks: build with the i686 MinGW-w64 toolchain (Arch/CachyOS: pacman -S mingw-w64-gcc python)
CC      = i686-w64-mingw32-gcc
AS      = i686-w64-mingw32-as
OBJCOPY = i686-w64-mingw32-objcopy
PYTHON  = python3
CFLAGS  = -O2 -Wall -Wextra -Isrc
LDFLAGS = -shared -s -static-libgcc
VERSION = 1.0

all: CompleteTweaks.asi

build/grab.bin build/touch.bin: build/%.bin: asm/studgrab/%.s asm/studgrab/players.inc asm/studgrab/collect.inc
	@mkdir -p build
	$(AS) -I asm/studgrab -o build/$*.o $<
	$(OBJCOPY) -O binary -j .text build/$*.o $@

build/hyst.bin: asm/stutterfix/hyst.s
	@mkdir -p build
	$(AS) -o build/hyst.o $<
	$(OBJCOPY) -O binary -j .text build/hyst.o $@

src/cave_code.h: build/grab.bin build/touch.bin build/hyst.bin tools/gen_cave_code.py
	$(PYTHON) tools/gen_cave_code.py build $@

CompleteTweaks.asi: src/completetweaks.c src/cave_code.h
	$(CC) $(CFLAGS) $(LDFLAGS) -o $@ src/completetweaks.c

dist: CompleteTweaks.asi
	@mkdir -p dist
	$(PYTHON) -c "import zipfile; z=zipfile.ZipFile('dist/CompleteTweaks-$(VERSION).zip','w',zipfile.ZIP_DEFLATED); [z.write(f) for f in ('CompleteTweaks.asi','CompleteTweaks.ini','README.md','LICENSE')]; z.close()"
	@echo "dist/CompleteTweaks-$(VERSION).zip"

clean:
	rm -rf build CompleteTweaks.asi src/cave_code.h dist

.PHONY: all dist clean
