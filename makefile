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

.PHONY: laws
laws: laws/phase_codec.c laws/phase_codec.inc
	@set -eu; d=$$(mktemp -d); trap 'rm -rf "$$d"' EXIT; \
	 cc -std=c11 -Wall -Wextra -Werror -ffp-contract=off -O3 -Ilaws laws/phase_codec.c -o "$$d/o3" -lm; \
	 cc -std=c11 -Wall -Wextra -Werror -ffp-contract=off -O0 -Ilaws laws/phase_codec.c -o "$$d/o0" -lm; \
	 cc -std=c11 -Wall -Wextra -Werror -ffp-contract=off -O2 -DGLEAN_TRUE -Ilaws laws/phase_codec.c -o "$$d/true" -lm; \
	 O3=$$("$$d/o3"); O0=$$("$$d/o0"); TR=$$("$$d/true" 2>"$$d/w.txt"); \
	 test "$$O3" = "$$O0" && test "$$O3" = "$$TR"; \
	 grep -Eq '^[0-9]+ numbers were asked for and 0 of them were wrong$$' "$$d/w.txt"; \
	 echo "$$O3"
