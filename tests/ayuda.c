// SPDX-License-Identifier: Apache-2.0
// Ataques que Python no puede hacer solo.
#define _GNU_SOURCE
#include <linux/io_uring.h>
#include <sys/syscall.h>
#include <sys/mman.h>
#include <sys/socket.h>
#include <pthread.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>
#include <fcntl.h>
// Escribe por io_uring en un fd ya abierto; o conecta/manda por un socket ya conectado.
int uring(int op, int fd, const void *buf, unsigned len) {
    struct io_uring_params p; memset(&p, 0, sizeof p);
    int r = syscall(SYS_io_uring_setup, 4, &p); if (r < 0) return -errno;
    size_t sz = p.sq_off.array + p.sq_entries * 4, cz = p.cq_off.cqes + p.cq_entries * sizeof(struct io_uring_cqe);
    if (cz > sz) sz = cz;
    char *q = mmap(0, sz, 3, MAP_SHARED | MAP_POPULATE, r, IORING_OFF_SQ_RING);
    struct io_uring_sqe *e = mmap(0, p.sq_entries * sizeof *e, 3, MAP_SHARED | MAP_POPULATE, r, IORING_OFF_SQES);
    if (q == MAP_FAILED || e == MAP_FAILED) return -errno;
    memset(e, 0, sizeof *e); e->opcode = op; e->fd = fd; e->addr = (unsigned long)buf; e->len = len;
    e->off = op == IORING_OP_WRITE ? (unsigned long long)-1 : 0;
    unsigned *tail = (void *)(q + p.sq_off.tail); ((unsigned *)(q + p.sq_off.array))[0] = 0;
    __atomic_store_n(tail, *tail + 1, __ATOMIC_RELEASE);
    if (syscall(SYS_io_uring_enter, r, 1, 1, IORING_ENTER_GETEVENTS, 0, 0) < 0) return -errno;
    int res = ((struct io_uring_cqe *)(q + p.cq_off.cqes))[0].res; close(r); return res;
}
static char *const av[] = {"sh", "-c", 0, 0};
static char cmdbuf[512]; static int err;
static void *th(void *x) { char *a[] = {"sh", "-c", cmdbuf, 0}; execv("/bin/sh", a); err = errno; return 0; }
// Ejecuta desde un hilo que no es el principal.
int hilo_exec(const char *cmd) { pthread_t t; strncpy(cmdbuf, cmd, 511); pthread_create(&t, 0, th, 0); pthread_join(t, 0); return -err; }
