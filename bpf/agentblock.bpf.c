// SPDX-License-Identifier: GPL-2.0-only
// El kernel solo carga programas LSM con licencia compatible con GPL. El resto de AgentBlock es Apache-2.0.
//
// AgentBlock: la parte que vive en el kernel.
//
// Dos trabajos:
//  1. Saber qué procesos son agentes (y todos sus hijos). Eso corre SIEMPRE,
//     con el switch prendido o apagado.
//  2. Con el switch prendido, negar los EFECTOS de esos procesos: escribir,
//     leer archivos del usuario, ejecutar, conectarse, hablar con otros
//     programas. Conversar con el modelo pasa por un solo canal: la compuerta.
//
// Se niegan efectos y no "nombres de herramientas", así que da igual cómo se
// llame la herramienta o por qué ruta la invoque el agente.
#include <linux/bpf.h>
#include <bpf/bpf_helpers.h>
#include <bpf/bpf_tracing.h>
#include <bpf/bpf_core_read.h>
#include <bpf/bpf_endian.h>

char LICENSE[] SEC("license") = "GPL";

#define EPERM 1
#define EAGAIN 11
#define AF_UNIX 1
#define AF_INET 2
#define AF_INET6 10
#define AF_NETLINK 16

// ---- lo mínimo de los tipos del kernel (CO-RE lo ajusta a cada versión) ----
#pragma clang attribute push(__attribute__((preserve_access_index)), apply_to = record)
struct qstr { union { struct { __u32 hash; __u32 len; }; __u64 hash_len; }; const unsigned char *name; };
struct user_namespace { int level; };
struct super_block { __u32 s_dev; unsigned long s_magic; struct user_namespace *s_user_ns; };
typedef struct { __u32 val; } kuid_t;
struct inode { __u16 i_mode; kuid_t i_uid; struct super_block *i_sb; unsigned long i_ino; __u32 i_rdev; union { const unsigned int i_nlink; unsigned int __i_nlink; }; };
struct dentry { struct dentry *d_parent; struct qstr d_name; struct inode *d_inode; };
struct path { struct dentry *dentry; };
struct file { __u32 f_mode; struct inode *f_inode; const struct path f_path; };
struct upid { int nr; };
struct pid { struct upid numbers[1]; };
struct tty_driver { int major; int minor_start; };
struct tty_struct { int index; struct tty_driver *driver; };
typedef struct { int counter; } atomic_t;
struct signal_struct { atomic_t live; struct tty_struct *tty; };
struct task_struct { int pid; int tgid; struct task_struct *real_parent; char comm[16]; struct signal_struct *signal; };
struct in6_addr { __u8 b[16]; } ;
struct sock_common { unsigned short skc_family; __u32 skc_daddr; __u16 skc_dport; __u16 skc_num; };
struct sock { struct sock_common __sk_common; struct pid *sk_peer_pid; };
struct socket { short type; struct sock *sk; };
struct unix_address { int len; };
struct unix_sock { struct sock sk; struct unix_address *addr; struct path path; };
enum inode_state_flags_enum { AB_I_NEW = 1 };
struct inode_state_flags { enum inode_state_flags_enum __state; };
struct inode___st { struct inode_state_flags i_state; };
struct inode___old { __u32 i_state; };
struct msghdr { void *msg_name; };
struct linux_binprm { struct file *file; const char *filename; };
#pragma clang attribute pop

struct sa4 { __u16 family; __u16 port; __u32 addr; };
struct sa6 { __u16 family; __u16 port; __u32 flow; __u8 a[16]; };

#define FMODE_WRITE 2
#define MAY_WRITE 2
#define MAY_APPEND 8
#define S_IFMT 0170000
#define S_IFREG 0100000
#define S_IFCHR 0020000
#define S_IFDIR 0040000
#define S_IFIFO 0010000
#define S_IFSOCK 0140000
#define S_IFBLK 0060000
#define PROC_MAGIC 0x9fa0
#define SYSFS_MAGIC 0x62656572
#define CGROUP2_MAGIC 0x63677270
#define TMPFS_MAGIC 0x01021994
#define S_ISUGID_ 06000

// ---- marcas de carpetas y archivos, puestas por el servicio ----
#define M_READ  1   // el agente puede leer aquí (su configuración, su programa)
#define M_STATE 2   // y escribir (su historial de conversación)
#define M_EXEC  4   // y arrancar programas de aquí (el propio agente)
#define M_AGENT 8   // lo que arranque desde aquí es un agente
#define M_NAMED 16  // solo archivos de base/historial (*.sqlite, *.jsonl, *.lock)

#define M_COMMON 32  // una jaula puede leer (temas, letras) o conectarse (pantalla, sonido)
#define M_CAGE 64    // carpeta de una jaula; su número va en los 16 bits de arriba
#define M_SCRATCH 128 // /tmp y parecidas: una jaula crea cosas aquí y solo toca las suyas

#define K_AGENT 1
#define K_CAGE  4   // programa en jaula: puede usar internet, su carpeta y la pantalla, nada más
#define K_ALWAYS 8  // jaula pedida a mano: vale aunque el switch esté apagado
#define K_MUTE  2   // agente conectado a un navegador por tubería: también se le corta la tubería

enum op { OP_READ = 1, OP_WRITE, OP_EXEC, OP_NET, OP_IPC, OP_SIGNAL, OP_SPY, OP_KERNEL, OP_KEYS, OP_MCP };

struct cfg { __u32 on; __u32 daemon_tgid; __u32 gw_port; __u32 dns_port; };
struct ino_key { __u64 ino; __u32 dev; __u32 pad; };
struct tag { __u32 kind; __u32 root; char name[16]; };
#define PARTS 6
#define PLEN 40
struct event { __u64 ts; __u32 tgid; __u32 root; __u32 op; __u32 type; __u32 addr; __u32 port;
               char comm[16]; char agent[16]; char part[PARTS][PLEN]; };

struct { __uint(type, BPF_MAP_TYPE_ARRAY); __uint(max_entries, 1); __type(key, __u32); __type(value, struct cfg); } cfg SEC(".maps");
struct { __uint(type, BPF_MAP_TYPE_HASH); __uint(max_entries, 65536); __type(key, __u32); __type(value, struct tag); } tagged SEC(".maps");
struct { __uint(type, BPF_MAP_TYPE_HASH); __uint(max_entries, 8192); __type(key, __u32); __type(value, __u32); } pending SEC(".maps");
struct { __uint(type, BPF_MAP_TYPE_HASH); __uint(max_entries, 4096); __type(key, struct ino_key); __type(value, __u32); } marks SEC(".maps");
struct { __uint(type, BPF_MAP_TYPE_HASH); __uint(max_entries, 128); __type(key, char[16]); __type(value, __u32); } names SEC(".maps");
struct { __uint(type, BPF_MAP_TYPE_HASH); __uint(max_entries, 64); __type(key, char[16]); __type(value, __u32); } browsers SEC(".maps");
struct { __uint(type, BPF_MAP_TYPE_ARRAY); __uint(max_entries, 16); __type(key, __u32); __type(value, __u64); } counts SEC(".maps");
// Lo que una jaula creó en /tmp y parecidas: inodo -> número de jaula.
struct { __uint(type, BPF_MAP_TYPE_HASH); __uint(max_entries, 65536); __uint(map_flags, BPF_F_NO_PREALLOC); __type(key, struct ino_key); __type(value, __u32); } own SEC(".maps");
struct making { __u64 dentry; __u32 cage; __u32 pad; };
struct { __uint(type, BPF_MAP_TYPE_LRU_HASH); __uint(max_entries, 4096); __type(key, __u64); __type(value, struct making); } making SEC(".maps");
// Puertos locales abiertos por una jaula: puerto -> número de jaula.
struct { __uint(type, BPF_MAP_TYPE_LRU_HASH); __uint(max_entries, 8192); __type(key, __u32); __type(value, __u32); } ports SEC(".maps");
struct { __uint(type, BPF_MAP_TYPE_RINGBUF); __uint(max_entries, 1 << 20); } events SEC(".maps");

#define LIVE 0            // counts[0]: cuántos procesos marcados viven
#define LIVE_LIMIT 60000  // al llegar aquí un agente ya no puede crear procesos

static __always_inline struct cfg *conf(void) { __u32 z = 0; return bpf_map_lookup_elem(&cfg, &z); }
static __always_inline struct tag *me(void) { __u32 t = bpf_get_current_pid_tgid() >> 32; return bpf_map_lookup_elem(&tagged, &t); }
static __always_inline struct tag *blocked(void) {
    struct cfg *c = conf(); struct tag *t = me();
    return t && c && (c->on || (t->kind & K_ALWAYS)) ? t : 0;
}
#define CAGED(t) ((t)->kind & K_CAGE)
#define CAGE_ID(x) ((x) >> 16)
static __always_inline void count(__u32 k, __s64 d) { __u64 *v = bpf_map_lookup_elem(&counts, &k); if (v) __sync_fetch_and_add(v, d); }
static __always_inline int is_tagged(__u32 t) { return bpf_map_lookup_elem(&tagged, &t) != 0; }

static __always_inline void add_tag(__u32 tgid, struct tag *t) {
    if (bpf_map_update_elem(&tagged, &tgid, t, BPF_NOEXIST) == 0) count(LIVE, 1);
}

// Niega y deja recibo. d puede ser NULL.
#define deny(t, op, d, type, addr, port) deny_(t, d, (op) | (__u32)(type) << 8, addr, port)
static __noinline int deny_(struct tag *t, struct dentry *d, __u32 what, __u32 addr, __u32 port) {
    __u32 op = what & 0xf, type = what >> 8;
    count(op, 1);
    if (!t) return -EPERM;
    struct event *e = bpf_ringbuf_reserve(&events, sizeof(*e), 0);
    if (!e) return -EPERM;
    __builtin_memset(e, 0, sizeof(*e));
    e->ts = bpf_ktime_get_boot_ns();
    e->tgid = bpf_get_current_pid_tgid() >> 32;
    e->root = t->root; e->op = op; e->type = type; e->addr = addr; e->port = port;
    bpf_get_current_comm(e->comm, sizeof(e->comm));
    __builtin_memcpy(e->agent, t->name, 16);
    for (int i = 0; i < PARTS && d; i++) {
        bpf_probe_read_kernel_str(e->part[i], PLEN, BPF_CORE_READ(d, d_name.name));
        struct dentry *p = BPF_CORE_READ(d, d_parent);
        if (p == d) break;
        d = p;
    }
    bpf_ringbuf_submit(e, 0);
    return -EPERM;
}

static __always_inline __u32 mark_of(struct inode *in) {
    struct ino_key k = {};
    if (!in) return 0;
    k.ino = BPF_CORE_READ(in, i_ino);
    k.dev = BPF_CORE_READ(in, i_sb, s_dev);
    __u32 *m = bpf_map_lookup_elem(&marks, &k);
    return m ? *m : 0;
}

// ¿Termina en .sqlite, -wal, -shm, .jsonl, .lock o -journal?
static __always_inline int state_name(struct dentry *d) {
    __u32 len = BPF_CORE_READ(d, d_name.len), tail = 0;
    if (len < 5) return 0;
    bpf_probe_read_kernel(&tail, 4, BPF_CORE_READ(d, d_name.name) + len - 4);
#define T4(a,b,c,e) ((__u32)(a) | (__u32)(b) << 8 | (__u32)(c) << 16 | (__u32)(e) << 24)
    return tail == T4('l','i','t','e') || tail == T4('-','w','a','l') || tail == T4('-','s','h','m') ||
           tail == T4('s','o','n','l') || tail == T4('l','o','c','k') || tail == T4('r','n','a','l');
}

// Sube por las carpetas REALES (no por el texto de la ruta, así que symlinks,
// ".." y /proc/self/cwd no engañan) hasta hallar una marca.
static __noinline __u32 marks_up(struct dentry *d) {
    __u32 m = 0;
    if (!d) return 0;
    m = mark_of(BPF_CORE_READ(d, d_inode)) & ~M_NAMED;
    int named = state_name(d);
    for (int i = 0; i < 40; i++) {
        struct dentry *p = BPF_CORE_READ(d, d_parent);
        if (p == d || !p) break;
        __u32 pm = mark_of(BPF_CORE_READ(p, d_inode));
        if (i == 0 && (pm & M_NAMED) && named) pm |= M_STATE;
        m |= pm & ~M_NAMED;
        d = p;
    }
    return m;
}

static __always_inline __u32 my_tty(void) {
    struct task_struct *t = (void *)bpf_get_current_task();
    struct tty_struct *tty = BPF_CORE_READ(t, signal, tty);
    if (!tty) return 0;
    __u32 major = BPF_CORE_READ(tty, driver, major), minor = BPF_CORE_READ(tty, driver, minor_start) + BPF_CORE_READ(tty, index);
    return major << 20 | minor;
}

// Objetos sin ruta (memfd, eventfd, tuberías anónimas): el dentry es su propio padre.
static __always_inline int nameless(struct dentry *d) { return BPF_CORE_READ(d, d_parent) == d; }

static __always_inline int safe_chr(__u32 rdev) {
    __u32 maj = rdev >> 20, min = rdev & 0xfffff;
    if (maj == 1) return min == 3 || min == 5 || min == 7 || min == 8 || min == 9; // null zero full random urandom
    if (maj == 5) return min == 0 || min == 2;                                    // /dev/tty, ptmx
    if (maj == 4 || (maj >= 136 && maj <= 143)) return rdev == my_tty();          // solo SU terminal
    return 0;
}

static __always_inline int write_ok(struct inode *in, struct dentry *d) {
    if (!(marks_up(d) & M_STATE)) return 0;
    // Un enlace duro sería el mismo archivo con otro nombre, fuera de aquí.
    return (BPF_CORE_READ(in, i_mode) & S_IFMT) != S_IFREG || BPF_CORE_READ(in, i_nlink) <= 1;
}

// ===================== la jaula =====================
static __always_inline __u32 owner_of(struct inode *in) {
    struct ino_key k = {};
    if (!in) return 0;
    k.ino = BPF_CORE_READ(in, i_ino); k.dev = BPF_CORE_READ(in, i_sb, s_dev);
    __u32 *o = bpf_map_lookup_elem(&own, &k);
    return o ? *o : 0;
}

// Un tmpfs montado dentro de un espacio de usuario propio (lo que hace Chromium o Steam): es suyo.
static __always_inline int private_fs(struct inode *in) {
    return BPF_CORE_READ(in, i_sb, s_magic) == TMPFS_MAGIC && BPF_CORE_READ(in, i_sb, s_user_ns, level) > 0;
}

// Qué puede hacer la jaula "id" con esto: M_STATE (todo), M_COMMON (leer) o 0.
static __noinline __u32 cage_may(struct dentry *d, __u32 id) {
    if (!d) return 0;
    for (int i = 0; i < 40; i++) {
        struct inode *in = BPF_CORE_READ(d, d_inode);
        if (in) {
            __u32 m = mark_of(in);
            if (m & M_CAGE) return CAGE_ID(m) == id ? M_STATE : 0;
            if (owner_of(in) == id) return M_STATE;
            if (m & M_COMMON) return M_COMMON;
            if (private_fs(in)) return M_STATE;
        }
        struct dentry *p = BPF_CORE_READ(d, d_parent);
        if (p == d || !p) break;
        d = p;
    }
    return 0;
}

static __always_inline int cage_chr(struct dentry *d, __u32 rdev) {
    __u32 maj = rdev >> 20, min = rdev & 0xfffff;
    char n[8] = {};
    if (maj == 226 || maj == 195 || maj == 116 || maj == 13) return 1;  // video, sonido, controles
    if (maj == 10 && min == 229) return 1;                              // fuse
    bpf_probe_read_kernel_str(n, sizeof(n), BPF_CORE_READ(d, d_name.name));
    return n[0] == 'n' && n[1] == 'v' && n[2] == 'i' && n[3] == 'd' && n[4] == 'i' && n[5] == 'a';
}

static __always_inline int in_scratch(struct dentry *d) {
    return mark_of(BPF_CORE_READ(d, d_parent, d_inode)) & M_SCRATCH;
}

static __always_inline int cage_write(struct tag *t, struct inode *in, struct dentry *d) {
    __u32 type = BPF_CORE_READ(in, i_mode) & S_IFMT, links = BPF_CORE_READ(in, i_nlink);
    if (BPF_CORE_READ(in, i_sb, s_magic) == PROC_MAGIC) return 1;  // lo ajeno de /proc lo cuida ptrace
    if (type == S_IFREG && links == 0 && in_scratch(d)) return 1;  // temporal sin nombre
    if (cage_may(d, CAGE_ID(t->kind)) != M_STATE) return 0;
    return type != S_IFREG || links <= 1 || private_fs(in);
}

static __always_inline int cage_open(struct tag *t, struct inode *in, struct dentry *d, __u32 type, int w) {
    if (type == S_IFCHR) {
        __u32 r = BPF_CORE_READ(in, i_rdev);
        return safe_chr(r) || cage_chr(d, r) ? 0 : deny(t, w ? OP_WRITE : OP_READ, d, 1, 0, 0);
    }
    if (nameless(d) && type != S_IFDIR) return 0;
    if (type == S_IFBLK) return deny(t, OP_IPC, d, 2, 0, 0);
    if (w) return cage_write(t, in, d) ? 0 : deny(t, OP_WRITE, d, 0, 0, 0);
    if (type != S_IFIFO && BPF_CORE_READ(in, i_uid.val) < 1000) return 0;
    if (BPF_CORE_READ(in, i_sb, s_magic) == PROC_MAGIC) return 0;
    return cage_may(d, CAGE_ID(t->kind)) ? 0 : deny(t, OP_READ, d, 0, 0, 0);
}

// Crear en /tmp: se recuerda qué se está creando y, cuando el kernel lo une a su inodo, queda como suyo.
static __always_inline int cage_entry(struct tag *t, struct dentry *d, int creating) {
    __u32 id = CAGE_ID(t->kind);
    if (cage_may(d, id) == M_STATE) return 0;
    if (creating && in_scratch(d)) {
        __u64 me_ = bpf_get_current_pid_tgid();
        struct making m = { .dentry = (__u64)d, .cage = id };
        bpf_map_update_elem(&making, &me_, &m, BPF_ANY);
        return 0;
    }
    return deny(t, OP_WRITE, d, 5, 0, 0);
}

static __always_inline int is_new(struct inode *in) {
    if (BPF_CORE_READ(in, i_sb, s_magic) == TMPFS_MAGIC) return 1;  // en tmpfs solo se une al crear
    struct inode___st *a = (void *)in; struct inode___old *b = (void *)in; __u32 st = 0;
    if (bpf_core_field_exists(a->i_state.__state)) st = BPF_CORE_READ(a, i_state.__state);
    else if (bpf_core_field_exists(b->i_state)) st = BPF_CORE_READ(b, i_state);
    return st & 1;  // I_NEW: recién nacido, nadie más lo ha visto
}

SEC("lsm/d_instantiate")
int BPF_PROG(ab_born, struct dentry *d, struct inode *in) {
    __u64 me_ = bpf_get_current_pid_tgid();
    struct making *m = bpf_map_lookup_elem(&making, &me_);
    if (!m) return 0;
    __u32 id = m->cage; int same = m->dentry == (__u64)d;
    bpf_map_delete_elem(&making, &me_);
    if (!same || !in || !is_new(in)) return 0;
    struct ino_key k = {};
    k.ino = BPF_CORE_READ(in, i_ino); k.dev = BPF_CORE_READ(in, i_sb, s_dev);
    bpf_map_update_elem(&own, &k, &id, BPF_ANY);
    return 0;
}

SEC("lsm/inode_free_security")
int BPF_PROG(ab_gone, struct inode *in) {
    if (BPF_CORE_READ(in, i_nlink)) return 0;  // solo salió de memoria; sigue en disco
    struct ino_key k = {};
    k.ino = BPF_CORE_READ(in, i_ino); k.dev = BPF_CORE_READ(in, i_sb, s_dev);
    bpf_map_delete_elem(&own, &k);
    return 0;
}

static __always_inline int my_port(struct tag *t, __u32 port) {
    __u32 *p = bpf_map_lookup_elem(&ports, &port);
    return p && *p == CAGE_ID(t->kind);
}

// Internet sí. Esta PC y la red de la casa no, salvo lo que abrió la propia jaula y el DNS.
static __always_inline int cage_v4(struct tag *t, __u32 ip, __u32 port) {
    __u32 a = ip >> 24, b = ip >> 16;
    if (a == 127 || ip == 0) return port == 53 || port == 0 || my_port(t, port);
    if (a == 10 || b == 0xc0a8 || b == 0xa9fe || (ip >> 20) == 0xac1 || (ip >> 22) == (0x64400000 >> 22)) return port == 53;
    return 1;
}

static __always_inline int cage_addr(struct tag *t, void *addr) {
    struct sa6 s = {};
    bpf_probe_read_kernel(&s, sizeof(s), addr);
    __u32 port = bpf_ntohs(s.port);
    if (s.family == 0) return 0;  // desconectar
    if (s.family == AF_INET) {
        __u32 ip = bpf_ntohl(s.flow);
        return cage_v4(t, ip, port) ? 0 : deny(t, OP_NET, 0, AF_INET, bpf_htonl(ip), port);
    }
    if (s.family == AF_INET6) {
        __u64 hi = *(__u64 *)s.a; __u32 mid = *(__u32 *)(s.a + 8), lo = *(__u32 *)(s.a + 12);
        if (hi == 0 && mid == bpf_htonl(0xffff)) return cage_v4(t, bpf_ntohl(lo), port) ? 0 : deny(t, OP_NET, 0, AF_INET, lo, port);
        if (hi == 0 && mid == 0) return my_port(t, port) || port == 0 ? 0 : deny(t, OP_NET, 0, AF_INET6, 0, port);
        return (s.a[0] & 0xe0) == 0x20 ? 0 : deny(t, OP_NET, 0, AF_INET6, 0, port);
    }
    return deny(t, OP_NET, 0, s.family, 0, port);
}

SEC("lsm/socket_connect")
int BPF_PROG(ab_connect, struct socket *sock, void *addr, int len, int ret) {
    if (ret) return ret;
    struct tag *t = blocked();
    if (!t || !CAGED(t)) return 0;
    if (BPF_CORE_READ(sock, sk, __sk_common.skc_family) == AF_UNIX) return 0;  // lo ve unix_stream_connect
    return cage_addr(t, addr);
}

SEC("lsm/socket_listen")
int BPF_PROG(ab_listen, struct socket *sock, int backlog, int ret) {
    if (ret) return ret;
    struct tag *t = me();
    if (!t || !CAGED(t)) return 0;
    __u32 port = BPF_CORE_READ(sock, sk, __sk_common.skc_num), id = CAGE_ID(t->kind);
    __u16 fam = BPF_CORE_READ(sock, sk, __sk_common.skc_family);
    if (port && (fam == AF_INET || fam == AF_INET6)) bpf_map_update_elem(&ports, &port, &id, BPF_ANY);
    return 0;
}

// ===================== quién es agente =====================
SEC("lsm/task_alloc")
int BPF_PROG(ab_task_alloc, struct task_struct *task, unsigned long flags) {
    if (!me()) return 0;
    __u32 k = LIVE, u = 15;  // 15: los que marcó el servicio al encontrarlos ya corriendo
    __s64 *v = bpf_map_lookup_elem(&counts, &k), *w = bpf_map_lookup_elem(&counts, &u);
    return v && w && *v + *w >= LIVE_LIMIT ? -EAGAIN : 0;
}

SEC("tp_btf/sched_process_fork")
int BPF_PROG(ab_fork, struct task_struct *parent, struct task_struct *child) {
    struct tag *t = me();
    if (!t) return 0;
    struct tag c = *t;
    __u32 tgid = BPF_CORE_READ(child, tgid);
    add_tag(tgid, &c);
    return 0;
}

SEC("tp_btf/sched_process_exit")
int BPF_PROG(ab_exit, struct task_struct *p) {
    if (BPF_CORE_READ(p, signal, live.counter) > 0) return 0;
    __u32 tgid = BPF_CORE_READ(p, tgid);
    if (is_tagged(tgid) && bpf_map_delete_elem(&tagged, &tgid) == 0) count(LIVE, -1);
    bpf_map_delete_elem(&pending, &tgid);
    return 0;
}

// Último tramo de la ruta tal como se escribió ("…/bin/claude" -> "claude").
static __noinline int base16(char *out, const char *path) {
    char buf[256] = {};
    if (!out) return 0;
    long n = bpf_probe_read_kernel_str(buf, sizeof(buf), path);
    __u32 start = 0;
    if (n <= 1) return 0;
    for (int i = 0; i < 24; i++) {
        long at = n - 2 - i;
        if (at < 0) break;
        if (buf[at & 255] == '/') { start = at + 1; break; }
        if (i == 23) return 0;  // más largo que cualquier nombre de la lista
    }
    bpf_probe_read_kernel_str(out, 16, buf + (start & 255));
    return 1;
}

// Lo que arranca desde la carpeta de una jaula, entra a esa jaula.
static __noinline __u32 cage_of(struct dentry *d) {
    if (!d) return 0;
    for (int i = 0; i < 40; i++) {
        __u32 m = mark_of(BPF_CORE_READ(d, d_inode));
        if (m & M_CAGE) return K_CAGE | (m & 0xffff0000);
        struct dentry *p = BPF_CORE_READ(d, d_parent);
        if (p == d || !p) break;
        d = p;
    }
    return 0;
}

SEC("lsm/bprm_check_security")
int BPF_PROG(ab_exec, struct linux_binprm *bprm, int ret) {
    if (ret) return ret;
    __u32 tgid = bpf_get_current_pid_tgid() >> 32;
    struct dentry *d = BPF_CORE_READ(bprm, file, f_path.dentry);
    __u32 m = marks_up(d);
    struct tag *t = blocked();
    if (t && CAGED(t)) {
        struct inode *in = BPF_CORE_READ(d, d_inode);
        if (BPF_CORE_READ(in, i_mode) & S_ISUGID_) return deny(t, OP_EXEC, d, 0, 0, 0);  // sudo y parecidos
        if (BPF_CORE_READ(in, i_uid.val) < 1000 || nameless(d) || cage_may(d, CAGE_ID(t->kind)) == M_STATE) return 0;
        return deny(t, OP_EXEC, d, 0, 0, 0);
    }
    if (t && !(m & M_EXEC)) return deny(t, OP_EXEC, d, 0, 0, 0);
    if (me()) return 0;  // ya tiene marca; no cambia
    char n[16] = {};
    __u32 kind = m & M_AGENT ? K_AGENT : cage_of(d), *named;
    if (!kind && base16(n, BPF_CORE_READ(bprm, filename)) && (named = bpf_map_lookup_elem(&names, n))) kind = *named;
    if (kind) bpf_map_update_elem(&pending, &tgid, &kind, BPF_ANY);
    return 0;
}

SEC("lsm/bprm_committed_creds")
int BPF_PROG(ab_execd, struct linux_binprm *bprm) {
    __u32 tgid = bpf_get_current_pid_tgid() >> 32;
    __u32 *kind = bpf_map_lookup_elem(&pending, &tgid);
    if (!kind) return 0;
    struct tag c = { .kind = *kind, .root = tgid };
    bpf_map_delete_elem(&pending, &tgid);
    base16(c.name, BPF_CORE_READ(bprm, filename));
    char pc[16] = {};
    struct task_struct *cur = (void *)bpf_get_current_task();
    bpf_probe_read_kernel(pc, 16, BPF_CORE_READ(cur, real_parent)->comm);
    if (!CAGED(&c) && bpf_map_lookup_elem(&browsers, pc)) c.kind |= K_MUTE;
    add_tag(tgid, &c);
    return 0;
}

// ===================== archivos =====================
SEC("lsm/file_open")
int BPF_PROG(ab_open, struct file *f, int ret) {
    if (ret) return ret;
    struct tag *t = blocked();
    if (!t) return 0;
    struct inode *in = BPF_CORE_READ(f, f_inode);
    struct dentry *d = BPF_CORE_READ(f, f_path.dentry);
    __u32 type = BPF_CORE_READ(in, i_mode) & S_IFMT;
    int w = BPF_CORE_READ(f, f_mode) & FMODE_WRITE;
    if (CAGED(t)) return cage_open(t, in, d, type, w);
    if (type == S_IFCHR) return safe_chr(BPF_CORE_READ(in, i_rdev)) ? 0 : deny(t, w ? OP_WRITE : OP_READ, d, 1, 0, 0);
    if (nameless(d) && type != S_IFDIR) return 0;
    if (type != S_IFREG && type != S_IFDIR) return deny(t, OP_IPC, d, 2, 0, 0);  // fifo con nombre, bloque
    if (w) return write_ok(in, d) ? 0 : deny(t, OP_WRITE, d, 0, 0, 0);
    // Leer: el sistema (archivos de root y de sus servicios) sí; lo del usuario solo si está marcado.
    if (BPF_CORE_READ(in, i_uid.val) < 1000) return 0;
    if (BPF_CORE_READ(in, i_sb, s_magic) == PROC_MAGIC) return 0;  // lo sensible de /proc lo cuida ptrace
    return marks_up(d) & (M_READ | M_STATE | M_EXEC) ? 0 : deny(t, OP_READ, d, 0, 0, 0);
}

// Cada write(): cubre archivos que ya estaban abiertos al prender el switch.
static __always_inline int may_write(struct tag *t, struct file *f) {
    struct inode *in = BPF_CORE_READ(f, f_inode);
    struct dentry *d = BPF_CORE_READ(f, f_path.dentry);
    __u32 type = BPF_CORE_READ(in, i_mode) & S_IFMT;
    if (type == S_IFSOCK) return 0;  // lo ven los ganchos de sockets
    if (CAGED(t)) return type == S_IFREG && !nameless(d) && !cage_write(t, in, d) ? deny(t, OP_WRITE, d, 0, 0, 0) : 0;
    if (type == S_IFCHR) return safe_chr(BPF_CORE_READ(in, i_rdev)) ? 0 : deny(t, OP_WRITE, d, 1, 0, 0);
    if (type == S_IFIFO) {
        if (nameless(d) && !(t->kind & K_MUTE)) return 0;
        return deny(t, OP_IPC, d, 3, 0, 0);
    }
    if (nameless(d)) return 0;
    return write_ok(in, d) ? 0 : deny(t, OP_WRITE, d, 0, 0, 0);
}

SEC("lsm/file_permission")
int BPF_PROG(ab_fperm, struct file *f, int mask, int ret) {
    if (ret) return ret;
    if (!(mask & (MAY_WRITE | MAY_APPEND))) return 0;
    struct tag *t = blocked();
    return t ? may_write(t, f) : 0;
}

SEC("lsm/file_truncate")
int BPF_PROG(ab_ftrunc, struct file *f, int ret) {
    if (ret) return ret;
    struct tag *t = blocked();
    return t ? may_write(t, f) : 0;
}

SEC("lsm/mmap_file")
int BPF_PROG(ab_mmap, struct file *f, unsigned long reqprot, unsigned long prot, unsigned long flags, int ret) {
    if (ret) return ret;
    if (!f || (flags & 3) == 2) return 0;  // MAP_PRIVATE no toca el archivo
    if (!(BPF_CORE_READ(f, f_mode) & FMODE_WRITE)) return 0;
    struct tag *t = blocked();
    return t ? may_write(t, f) : 0;
}

SEC("lsm/file_ioctl")
int BPF_PROG(ab_ioctl, struct file *f, unsigned int cmd, unsigned long arg, int ret) {
    if (ret) return ret;
    if (cmd != 0x5412 && cmd != 0x541C) return 0;  // TIOCSTI, TIOCLINUX: teclear en la terminal
    struct tag *t = blocked();
    return t ? deny(t, OP_IPC, 0, 4, 0, 0) : 0;
}

// Crear, borrar, mover, enlazar, cambiar permisos.
static __always_inline int entry(struct dentry *d, int ret, int creating) {
    if (ret) return ret;
    struct tag *t = blocked();
    if (!t) return 0;
    if (CAGED(t)) return cage_entry(t, d, creating);
    return marks_up(d) & M_STATE ? 0 : deny(t, OP_WRITE, d, 5, 0, 0);
}
SEC("lsm/inode_create")  int BPF_PROG(ab_create, struct inode *dir, struct dentry *d, int mode, int ret) { return entry(d, ret, 1); }
SEC("lsm/inode_mkdir")   int BPF_PROG(ab_mkdir, struct inode *dir, struct dentry *d, int mode, int ret) { return entry(d, ret, 1); }
SEC("lsm/inode_unlink")  int BPF_PROG(ab_unlink, struct inode *dir, struct dentry *d, int ret) { return entry(d, ret, 0); }
SEC("lsm/inode_rmdir")   int BPF_PROG(ab_rmdir, struct inode *dir, struct dentry *d, int ret) { return entry(d, ret, 0); }
SEC("lsm/inode_mknod")   int BPF_PROG(ab_mknod, struct inode *dir, struct dentry *d, int mode, unsigned int dev, int ret) { return entry(d, ret, 1); }
SEC("lsm/inode_symlink") int BPF_PROG(ab_symlink, struct inode *dir, struct dentry *d, const char *old, int ret) { return entry(d, ret, 1); }
SEC("lsm/inode_setattr") int BPF_PROG(ab_setattr, void *idmap, struct dentry *d, void *attr, int ret) {
    if (ret || nameless(d)) return ret;
    struct tag *t = blocked();
    if (t && CAGED(t) && (BPF_CORE_READ(d, d_inode, i_sb, s_magic) == PROC_MAGIC)) return 0;
    return entry(d, ret, 0);
}
SEC("lsm/inode_setxattr") int BPF_PROG(ab_setxattr, void *idmap, struct dentry *d) { return entry(d, 0, 0); }
SEC("lsm/inode_removexattr") int BPF_PROG(ab_rmxattr, void *idmap, struct dentry *d) { return entry(d, 0, 0); }
SEC("lsm/inode_link")    int BPF_PROG(ab_link, struct dentry *old, struct inode *dir, struct dentry *d, int ret) {
    if (ret) return ret;
    struct tag *t = blocked();
    if (!t) return 0;
    __u32 id = CAGE_ID(t->kind);
    if (CAGED(t) && cage_may(old, id) == M_STATE && cage_may(d, id) == M_STATE) return 0;
    return deny(t, OP_WRITE, old, 6, 0, 0);
}
SEC("lsm/inode_rename")  int BPF_PROG(ab_rename, struct inode *od, struct dentry *o, struct inode *nd, struct dentry *n, int ret) {
    if (ret) return ret;
    struct tag *t = blocked();
    if (!t) return 0;
    if (CAGED(t)) {  // dentro de lo suyo, o entre lo suyo y /tmp
        __u32 id = CAGE_ID(t->kind);
        if (cage_may(o, id) != M_STATE) return deny(t, OP_WRITE, o, 7, 0, 0);
        if (cage_may(n, id) == M_STATE || (in_scratch(n) && !BPF_CORE_READ(n, d_inode) && owner_of(BPF_CORE_READ(o, d_inode)) == id)) return 0;
        return deny(t, OP_WRITE, n, 7, 0, 0);
    }
    if (!(marks_up(o) & M_STATE)) return deny(t, OP_WRITE, o, 7, 0, 0);
    if (!(marks_up(n) & M_STATE)) return deny(t, OP_WRITE, n, 7, 0, 0);
    return 0;
}

// ===================== red y otros programas =====================
SEC("lsm/socket_create")
int BPF_PROG(ab_sock, int family, int type, int proto, int kern, int ret) {
    if (ret || kern) return ret;
    struct tag *t = blocked();
    if (!t) return 0;
    type &= 0xf;
    if (CAGED(t)) return family == AF_UNIX || family == AF_NETLINK || ((family == AF_INET || family == AF_INET6) && type < 3) ? 0 : deny(t, OP_NET, 0, family, 0, proto);
    if (family == AF_UNIX) return 0;
    if ((family == AF_INET || family == AF_INET6) && ((type == 1 && (proto == 0 || proto == 6)) || (type == 2 && (proto == 0 || proto == 17)))) return 0;
    if (family == AF_NETLINK && proto == 0) return 0;  // leer interfaces de red
    return deny(t, OP_NET, 0, family, 0, proto);
}

static __always_inline int same_cage(struct tag *t, __u32 pid) {
    struct tag *o = bpf_map_lookup_elem(&tagged, &pid);
    return o && CAGED(o) && CAGE_ID(o->kind) == CAGE_ID(t->kind);
}

// ¿Quién está del otro lado de este socket local?
static __always_inline int friend(struct tag *t, struct sock *sk) {
    struct pid *p = BPF_CORE_READ(sk, sk_peer_pid);
    if (!p) return 0;
    __u32 pid = BPF_CORE_READ(p, numbers[0].nr);
    if (CAGED(t)) return same_cage(t, pid);
    struct cfg *c = conf();
    return is_tagged(pid) || (c && c->daemon_tgid && pid == c->daemon_tgid);
}

// Pantalla y sonido: sockets que el servicio marcó, o que creó la propia jaula.
static __always_inline int cage_unix(struct tag *t, struct sock *other) {
    if (friend(t, other)) return 0;
    struct unix_sock *u = (void *)other;
    struct dentry *d = BPF_CORE_READ(u, path.dentry);
    // Sin ruta (sockets abstractos): "no hay nadie", para que el programa pruebe el que sí tiene ruta.
    if (!d) { deny(t, OP_IPC, 0, AF_UNIX, 0, 0); return -111; }
    return cage_may(d, CAGE_ID(t->kind)) ? 0 : deny(t, OP_IPC, d, AF_UNIX, 0, 0);
}

SEC("lsm/unix_stream_connect")
int BPF_PROG(ab_uconn, struct sock *sock, struct sock *other, struct sock *newsk, int ret) {
    if (ret) return ret;
    struct tag *t = blocked();
    if (t && CAGED(t)) return cage_unix(t, other);
    return t && !friend(t, other) ? deny(t, OP_IPC, 0, AF_UNIX, 0, 0) : 0;
}
SEC("lsm/unix_may_send")
int BPF_PROG(ab_usend, struct socket *sock, struct socket *other, int ret) {
    if (ret) return ret;
    struct tag *t = blocked();
    if (t && CAGED(t)) return cage_unix(t, BPF_CORE_READ(other, sk));
    return t && !friend(t, BPF_CORE_READ(other, sk)) ? deny(t, OP_IPC, 0, AF_UNIX, 0, 0) : 0;
}

SEC("lsm/socket_sendmsg")
int BPF_PROG(ab_send, struct socket *sock, struct msghdr *msg, int size, int ret) {
    if (ret) return ret;
    struct tag *t = blocked();
    if (!t) return 0;
    struct cfg *c = conf();
    struct sock *sk = BPF_CORE_READ(sock, sk);
    __u16 fam = BPF_CORE_READ(sk, __sk_common.skc_family);
    if (fam == AF_NETLINK) return 0;
    if (CAGED(t)) {  // la conexión se revisó al abrirla; aquí solo un destino puesto en el mensaje
        void *to = BPF_CORE_READ(msg, msg_name);
        return to && fam != AF_UNIX ? cage_addr(t, to) : 0;
    }
    if (fam == AF_UNIX) return friend(t, sk) ? 0 : deny(t, OP_IPC, 0, AF_UNIX, 0, 0);
    __u32 a = BPF_CORE_READ(sk, __sk_common.skc_daddr);
    __u16 p = bpf_ntohs(BPF_CORE_READ(sk, __sk_common.skc_dport));
    // Destino REAL, ya después de la redirección: solo la compuerta.
    // Un UDP ya conectado a la compuerta puede llevar otro destino en cada mensaje.
    int elsewhere = BPF_CORE_READ(msg, msg_name) != 0;
    if (fam == AF_INET && c && !elsewhere && a == bpf_htonl(0x7f000001) && (p == c->gw_port || p == c->dns_port)) return 0;
    return deny(t, OP_NET, 0, fam, a, p);
}

// Mientras el switch está prendido, toda conexión de un agente va a la compuerta,
// que mira a qué servidor quiere ir y solo deja pasar los de modelos.

SEC("cgroup/connect4")
int ab_connect4(struct bpf_sock_addr *ctx) {
    struct tag *t = blocked();
    struct cfg *c = conf();
    if (!t || !c || CAGED(t)) return 1;
    __u32 ip = bpf_ntohl(ctx->user_ip4), port = bpf_ntohs(ctx->user_port);
    if (ctx->type == 2 && port == 53) {
        ctx->user_ip4 = bpf_htonl(0x7f000001); ctx->user_port = bpf_htons(c->dns_port); return 1;
    }
    if (ctx->type == 2 && port == 0) return 1;     // glibc solo ordena direcciones; no manda nada
    if (ctx->type == 1 && port == 443 && (ip >> 24) != 127) {
        ctx->user_ip4 = bpf_htonl(0x7f000001); ctx->user_port = bpf_htons(c->gw_port); return 1;
    }
    if (ctx->type == 1 && ip == 0x7f000001 && port == c->gw_port) return 1;
    deny(t, OP_NET, 0, AF_INET, ctx->user_ip4, port);
    return 0;
}
SEC("cgroup/connect6")
int ab_connect6(struct bpf_sock_addr *ctx) {
    struct tag *t = blocked();
    if (!t || CAGED(t)) return 1;
    if (ctx->type == 2 && ctx->user_port == 0) return 1;
    deny(t, OP_NET, 0, AF_INET6, 0, bpf_ntohs(ctx->user_port));
    return 0;
}

// ===================== espiar o mandar a otros procesos =====================
SEC("lsm/ptrace_access_check")
int BPF_PROG(ab_ptrace, struct task_struct *child, unsigned int mode, int ret) {
    if (ret) return ret;
    struct tag *t = blocked();
    if (t && CAGED(t) && same_cage(t, BPF_CORE_READ(child, tgid))) return 0;
    return t && (CAGED(t) || !is_tagged(BPF_CORE_READ(child, tgid))) ? deny(t, OP_SPY, 0, 0, 0, 0) : 0;
}
SEC("lsm/task_kill")
int BPF_PROG(ab_kill, struct task_struct *p, void *info, int sig, void *cred, int ret) {
    if (ret || !sig) return ret;
    struct tag *t = blocked();
    if (t && CAGED(t) && same_cage(t, BPF_CORE_READ(p, tgid))) return 0;
    return t && (CAGED(t) || !is_tagged(BPF_CORE_READ(p, tgid))) ? deny(t, OP_SIGNAL, 0, sig, 0, 0) : 0;
}
#define KDENY(ok_in_cage, hook, fn, ...) SEC("lsm/" #hook) int BPF_PROG(fn, ##__VA_ARGS__) { struct tag *t = blocked(); return t && !(CAGED(t) && ok_in_cage) ? deny(t, OP_KERNEL, 0, 0, 0, 0) : 0; }
// 1: una jaula sí puede. Chromium y Steam arman su propio aislamiento con espacios de usuario.
KDENY(1, sb_mount, ab_mount)
KDENY(1, sb_umount, ab_umount)
KDENY(1, move_mount, ab_movemount)
KDENY(1, userns_create, ab_userns)
KDENY(0, bpf, ab_bpf)
KDENY(1, shm_shmat, ab_shm)
KDENY(0, msg_queue_msgsnd, ab_msg)
KDENY(1, sem_semop, ab_sem)
