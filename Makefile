# ======================================================================= #
#                          ACK CONFIGURATION                              #
#                      (Edit this before building)                        #
# ======================================================================= #

# What platform to build for by default?

DEFAULT_PLATFORM ?= pc86

# Which architectures should get built?
# Override from the command line or environment with PLATS="linuxarm em44"
# (or ACK_PLATS="..."). build/ab.mk tracks PLATS in $(OBJ)/vars.txt and
# regenerates build.ninja automatically when it changes.

ifeq ($(origin PLATS),undefined)
ifeq ($(MAKECMDGOALS),check-quick)
PLATS = em44 em22
else
PLATS = all
endif
endif
ifneq ($(ACK_PLATS),)
PLATS := $(ACK_PLATS)
endif
# PLATS = linux386 linuxppc linuxmips

# Where should the ACK put its temporary files?

ifeq ($(TMPDIR),)
ACK_TEMP_DIR ?= /tmp
else
ACK_TEMP_DIR ?= $(TMPDIR)
endif

INSDIR = $(OBJ)/staging

# Where is the ACK going to be installed, eventually? If you don't want to
# install it and just want to run the ACK from the build directory
# ($(TMPDIR)/ack-build/staging, by default), leave this as $(INSDIR).

ifeq ($(OS),Windows_NT)
PREFIX ?= c:/ack
else
PREFIX ?= /opt/pkg/ack
#PREFIX = $(INSDIR)
endif

# What build flags do you want to use for native code?

CFLAGS ?= -g -Os \
	-fno-strict-aliasing \
	-Werror=return-type \
	-Werror=implicit-function-declaration \
	-Werror=strict-prototypes \
	-DUNREACHABLE_CODE='__builtin_unreachable()' \
	-DNORETURN=_Noreturn

LDFLAGS ?= -g

ifeq ($(ACK_SANITIZE),1)
SANITIZE_FLAGS ?= -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer
CFLAGS += $(SANITIZE_FLAGS)
LDFLAGS += $(SANITIZE_FLAGS)
endif

export ACK_WERROR

HOSTCFLAGS = $(CFLAGS)
HOSTLDFLAGS = $(LDFLAGS)
ACKCFLAGS = -O
ACKLDFLAGS =

# Various commands.

LUA ?= lua

.PHONY: all check-quick check-arm check-avr check-wasm check-sanitize
all: +all

check-quick: +quick-tools
	$(PYTHON) scripts/ack-test.py --staging $(INSDIR) --suite quick

check-arm: +compiler
	$(PYTHON) scripts/ack-test.py --staging $(INSDIR) --suite arm

check-avr: +compiler
	$(PYTHON) scripts/ack-test.py --staging $(INSDIR) --suite avr

check-wasm:
	$(PYTHON) scripts/ack-test.py --staging $(INSDIR) --suite wasm

check-sanitize:
	$(PYTHON) scripts/test-compiler-sanitizers.py

# Custom rule to build the installer.

ack-setup.exe: etc/windows-installer.nsi all
	makensis -dBUILDDIR="$$(realpath $(INSDIR))" -dOUTFILE="$$(realpath $@)" $<

install: all
	@mkdir -p $(PREFIX)
	tar cf - -C $(INSDIR) . | tar xvf - -C $(PREFIX)

PLATIND = $(INSDIR)/share/ack
PLATDEP = $(INSDIR)/lib/ack
export PLATS

AB_ENABLE_PROGRESS_INFO = false
include build/ab.mk
