/* The clock that a program sees, so that a real-time game can stand still while an agent thinks.
 *
 * The tester stops the program with SIGSTOP. That alone is not enough: the system's clock goes on, so the game would find after
 * each pause that minutes have passed. This library is loaded into the program (LD_PRELOAD) and takes the pauses out of every
 * clock it reads. It can also make the clock slower, for a machine that draws the game too slowly.
 *
 * game time = game_anchor + (real time - real_anchor) * speed, all from CLOCK_MONOTONIC in nanoseconds. The tester writes the
 * four numbers into a shared file, and only while the program is stopped, so no lock is needed.
 *
 * Build: cc -shared -fPIC -O2 -o clock.so clock.c -ldl -lpthread
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <pthread.h>
#include <semaphore.h>
#include <stdint.h>
#include <stdlib.h>
#include <sys/epoll.h>
#include <sys/mman.h>
#include <sys/select.h>
#include <sys/syscall.h>
#include <sys/time.h>
#include <time.h>
#include <unistd.h>

#define SECOND 1000000000LL

struct shared {
    int64_t real_anchor;
    int64_t game_anchor;
    double speed;
    int64_t loaded; /* set to 1 here, so that the tester knows that the library is in use */
};

static struct shared standing = {0, 0, 1.0, 0};
static struct shared *volatile shared = &standing;

static int (*real_clock_gettime)(clockid_t, struct timespec *);
static int (*real_cond_timedwait)(pthread_cond_t *, pthread_mutex_t *, const struct timespec *);
static int (*real_cond_clockwait)(pthread_cond_t *, pthread_mutex_t *, clockid_t, const struct timespec *);
static int (*real_sem_timedwait)(sem_t *, const struct timespec *);
static int (*real_sem_clockwait)(sem_t *, clockid_t, const struct timespec *);
static int (*real_poll)(struct pollfd *, nfds_t, int);
static int (*real_ppoll)(struct pollfd *, nfds_t, const struct timespec *, const sigset_t *);
static int (*real_select)(int, fd_set *, fd_set *, fd_set *, struct timeval *);
static int (*real_epoll_wait)(int, struct epoll_event *, int, int);

static void find(void *slot, const char *name) {
    *(void **)slot = dlsym(RTLD_NEXT, name);
}

__attribute__((constructor)) static void start(void) {
    static int done;
    if (done) return;
    done = 1;
    find(&real_clock_gettime, "clock_gettime");
    find(&real_cond_clockwait, "pthread_cond_clockwait");
    find(&real_sem_timedwait, "sem_timedwait");
    find(&real_sem_clockwait, "sem_clockwait");
    find(&real_poll, "poll");
    find(&real_ppoll, "ppoll");
    find(&real_select, "select");
    find(&real_epoll_wait, "epoll_wait");
#if defined(__x86_64__)
    /* There are two versions of this one, and a plain dlsym may find the old one, which cannot read today's variables. */
    *(void **)&real_cond_timedwait = dlvsym(RTLD_NEXT, "pthread_cond_timedwait", "GLIBC_2.3.2");
#endif
    if (!real_cond_timedwait) find(&real_cond_timedwait, "pthread_cond_timedwait");

    const char *path = getenv("PLAYTESTER_CLOCK");
    if (!path) return;
    int file = open(path, O_RDWR | O_CLOEXEC);
    if (file < 0) return;
    void *page = mmap(NULL, sizeof(struct shared), PROT_READ | PROT_WRITE, MAP_SHARED, file, 0);
    close(file);
    if (page == MAP_FAILED) return;
    shared = page;
    shared->loaded = 1;
}

static int64_t real_now(clockid_t clock) {
    struct timespec t;
    if (real_clock_gettime) real_clock_gettime(clock, &t);
    else syscall(SYS_clock_gettime, clock, &t);
    return t.tv_sec * SECOND + t.tv_nsec;
}

/* How far the program's clocks are behind the real ones. */
static int64_t behind(void) {
    int64_t real = real_now(CLOCK_MONOTONIC);
    struct shared *s = shared;
    if (s == &standing) return 0;
    return real - (s->game_anchor + (int64_t)((double)(real - s->real_anchor) * s->speed));
}

static int64_t game_now(clockid_t clock) {
    return real_now(clock) - behind();
}

static int follows(clockid_t clock) {
    return clock == CLOCK_REALTIME || clock == CLOCK_MONOTONIC || clock == CLOCK_MONOTONIC_RAW || clock == CLOCK_BOOTTIME ||
           clock == CLOCK_REALTIME_COARSE || clock == CLOCK_MONOTONIC_COARSE;
}

static struct timespec as_timespec(int64_t ns) {
    if (ns < 0) ns = 0;
    struct timespec t = {ns / SECOND, ns % SECOND};
    return t;
}

static int64_t as_ns(const struct timespec *t) {
    return t->tv_sec * SECOND + t->tv_nsec;
}

/* A length of game time as a length of real time. */
static int64_t stretch(int64_t ns) {
    double speed = shared->speed;
    return speed > 0 ? (int64_t)((double)ns / speed) : ns;
}

/* ---- reading the time ---- */

int clock_gettime(clockid_t clock, struct timespec *t) {
    if (!real_clock_gettime) start();
    if (!follows(clock)) {
        return real_clock_gettime ? real_clock_gettime(clock, t) : (int)syscall(SYS_clock_gettime, clock, t);
    }
    *t = as_timespec(game_now(clock));
    return 0;
}

int gettimeofday(struct timeval *restrict t, void *restrict zone) {
    (void)zone;
    int64_t now = game_now(CLOCK_REALTIME);
    t->tv_sec = now / SECOND;
    t->tv_usec = now % SECOND / 1000;
    return 0;
}

time_t time(time_t *t) {
    time_t now = game_now(CLOCK_REALTIME) / SECOND;
    if (t) *t = now;
    return now;
}

int timespec_get(struct timespec *t, int base) {
    if (base != TIME_UTC) return 0;
    *t = as_timespec(game_now(CLOCK_REALTIME));
    return base;
}

/* ---- sleeping ---- */

static int sleep_until(int64_t game_deadline, struct timespec *left) {
    for (;;) {
        int64_t missing = game_deadline - game_now(CLOCK_MONOTONIC);
        if (missing <= 0) return 0;
        struct timespec part = as_timespec(stretch(missing));
        if (syscall(SYS_clock_nanosleep, CLOCK_MONOTONIC, 0, &part, NULL) != 0 && errno == EINTR) {
            if (left) *left = as_timespec(game_deadline - game_now(CLOCK_MONOTONIC));
            return EINTR;
        }
    }
}

int clock_nanosleep(clockid_t clock, int flags, const struct timespec *want, struct timespec *left) {
    if (!follows(clock)) {
        return syscall(SYS_clock_nanosleep, clock, flags, want, left) == 0 ? 0 : errno;
    }
    if (want->tv_nsec < 0 || want->tv_nsec >= SECOND) return EINVAL;
    int64_t length = as_ns(want);
    if (flags & TIMER_ABSTIME) {
        length -= game_now(clock);
        left = NULL;
    }
    int saved = errno;
    int result = sleep_until(game_now(CLOCK_MONOTONIC) + length, left);
    errno = saved;
    return result;
}

int nanosleep(const struct timespec *want, struct timespec *left) {
    int result = clock_nanosleep(CLOCK_MONOTONIC, 0, want, left);
    if (result) errno = result;
    return result ? -1 : 0;
}

int usleep(useconds_t us) {
    struct timespec want = as_timespec((int64_t)us * 1000);
    return nanosleep(&want, NULL);
}

unsigned sleep(unsigned seconds) {
    struct timespec want = {seconds, 0}, left = {0, 0};
    return nanosleep(&want, &left) == 0 ? 0 : (unsigned)left.tv_sec + 1;
}

/* ---- waiting for something, with a deadline on the program's clock ---- */

/* The kernel counts in real time, so the deadline is moved. */
static struct timespec real_deadline(clockid_t clock, const struct timespec *deadline) {
    return as_timespec(real_now(clock) + stretch(as_ns(deadline) - game_now(clock)));
}

/* A condition variable knows its clock but does not tell. The clocks are decades apart, so the nearer one is meant. */
static clockid_t clock_of(const struct timespec *deadline) {
    int64_t wall = llabs(as_ns(deadline) - game_now(CLOCK_REALTIME));
    int64_t steady = llabs(as_ns(deadline) - game_now(CLOCK_MONOTONIC));
    return wall < steady ? CLOCK_REALTIME : CLOCK_MONOTONIC;
}

/* A pause may have used up the time in the kernel's eyes, but not in the game's. For a condition variable, waking up without
 * a reason is allowed, and every caller must be ready for it. */
int pthread_cond_timedwait(pthread_cond_t *c, pthread_mutex_t *m, const struct timespec *deadline) {
    if (!real_cond_timedwait) start();
    clockid_t clock = clock_of(deadline);
    struct timespec real = real_deadline(clock, deadline);
    int result = real_cond_timedwait(c, m, &real);
    return result == ETIMEDOUT && game_now(clock) < as_ns(deadline) ? 0 : result;
}

int pthread_cond_clockwait(pthread_cond_t *c, pthread_mutex_t *m, clockid_t clock, const struct timespec *deadline) {
    if (!real_cond_clockwait) start();
    struct timespec real = real_deadline(clock, deadline);
    int result = real_cond_clockwait(c, m, clock, &real);
    return result == ETIMEDOUT && game_now(clock) < as_ns(deadline) ? 0 : result;
}

int sem_timedwait(sem_t *s, const struct timespec *deadline) {
    if (!real_sem_timedwait) start();
    for (;;) {
        struct timespec real = real_deadline(CLOCK_REALTIME, deadline);
        int result = real_sem_timedwait(s, &real);
        if (result == 0 || errno != ETIMEDOUT || game_now(CLOCK_REALTIME) >= as_ns(deadline)) return result;
    }
}

int sem_clockwait(sem_t *s, clockid_t clock, const struct timespec *deadline) {
    if (!real_sem_clockwait) start();
    for (;;) {
        struct timespec real = real_deadline(clock, deadline);
        int result = real_sem_clockwait(s, clock, &real);
        if (result == 0 || errno != ETIMEDOUT || game_now(clock) >= as_ns(deadline)) return result;
    }
}

static int stretch_ms(int ms) {
    if (ms <= 0) return ms;
    int64_t real = stretch(ms);
    return real > 0x7fffffff ? 0x7fffffff : (int)real;
}

int poll(struct pollfd *files, nfds_t count, int ms) {
    if (!real_poll) start();
    return real_poll(files, count, stretch_ms(ms));
}

int ppoll(struct pollfd *files, nfds_t count, const struct timespec *limit, const sigset_t *mask) {
    if (!real_ppoll) start();
    if (!limit) return real_ppoll(files, count, NULL, mask);
    struct timespec real = as_timespec(stretch(as_ns(limit)));
    return real_ppoll(files, count, &real, mask);
}

int select(int count, fd_set *in, fd_set *out, fd_set *bad, struct timeval *limit) {
    if (!real_select) start();
    if (!limit) return real_select(count, in, out, bad, NULL);
    int64_t us = stretch(limit->tv_sec * 1000000LL + limit->tv_usec);
    struct timeval real = {us / 1000000, us % 1000000};
    return real_select(count, in, out, bad, &real);
}

int epoll_wait(int epoll, struct epoll_event *events, int most, int ms) {
    if (!real_epoll_wait) start();
    return real_epoll_wait(epoll, events, most, stretch_ms(ms));
}
