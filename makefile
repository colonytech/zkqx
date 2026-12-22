CC ?= cc
CFLAGS := -std=c11 -O2 -Wall -Wextra -Werror -fPIC -Ivendor/qbit/native
SHARED := $(if $(filter Darwin,$(shell uname -s)),-dynamiclib,-shared)
.PHONY: all lean check test verify
all: .build/phase.so
.build/phase.so: vendor/qbit/native/qbit.c vendor/qbit/native/qbit.h native/phase.c
	@mkdir -p .build
	$(CC) $(CFLAGS) $(SHARED) vendor/qbit/native/qbit.c native/phase.c -o $@
lean:
	python3 tools/prove.py
test check: all
	python3 tools/check.py
	sh tools/local-clock.sh
verify: lean check
