# SPDX-License-Identifier: Apache-2.0
# El .o ya viene compilado: en la PC no hace falta compilar nada.
agentblock/agentblock.bpf.o: bpf/agentblock.bpf.c
	clang -O2 -g -fdebug-compilation-dir=. -target bpf -D__TARGET_ARCH_x86 -I/usr/include/x86_64-linux-gnu -Wall -Wno-unused-parameter -Wno-missing-declarations -c $< -o $@
	llvm-strip -g $@
