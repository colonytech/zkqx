CC ?= cc
CFLAGS := -std=c11 -O2 -Wall -Wextra -Werror -fPIC -Ivendor/qubit/native
SHARED := $(if $(filter Darwin,$(shell uname -s)),-dynamiclib,-shared)
.PHONY: all lean check test verify
all: .build/phase.so
.build/phase.so: vendor/qubit/native/qubit.c vendor/qubit/native/qubit.h native/phase.c
	@mkdir -p .build
	$(CC) $(CFLAGS) $(SHARED) vendor/qubit/native/qubit.c native/phase.c -o $@
lean:
	python3 tools/prove.py
test check: all
	python3 tools/check.py
	sh tools/local-clock.sh
verify: lean check
