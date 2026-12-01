/* Checked VM-memory projection of terminal operations. */
#include <errno.h>
#include "em_mon.h"
#include "global.h"
#include "hostio.h"

#include "mem.h"
#include "monstruct.h"
#include "whatever.h"

#ifndef __EMSCRIPTEN__
#include <termios.h>

/* sgtty's speed indices are an EM ABI, never host speed_t values. */
static const speed_t em_speeds[] = {
    B0, B50, B75, B110, B134, B150, B200, B300,
    B600, B1200, B1800, B2400, B4800, B9600, B19200, B38400
};

static int em_speed(speed_t speed)
{
    int i;
    for (i = 0; i < 16; ++i)
        if (em_speeds[i] == speed) return i;
    errno = EINVAL;
    return -1;
}
#endif

/* Native implementations translate the supported V7 sgtty fields to POSIX
 * termios. Unknown sgtty modes fail rather than being silently ignored.
 * Emscripten's default TTY.tcsets is a successful no-op; it is deliberately
 * not used to pretend that an in-browser terminal changed its mode. */
int em_termios(int fd, int request, ptr address)
{
#ifndef __EMSCRIPTEN__
    struct termios tty;
    int ispeed, ospeed, flags;
    enum { EM_CBREAK = 2, EM_ECHO = 8, EM_CRMOD = 16, EM_RAW = 32,
           EM_ODDP = 64, EM_EVENP = 128 };
#endif
    if (request != EM_TIOCGETP && request != EM_TIOCSETP && request != EM_TIOCSETN) {
        errno = EINVAL;
        return -1;
    }
#ifdef __EMSCRIPTEN__
    errno = ENOTTY;
    return -1;
#else
    if (tcgetattr(fd, &tty) == -1) return -1;
    if (memfault(address, V7sg_sz)) return -1;
    if (request == EM_TIOCGETP) {
        ispeed = em_speed(cfgetispeed(&tty));
        ospeed = em_speed(cfgetospeed(&tty));
        if (ispeed < 0 || ospeed < 0) return -1;
        flags = 0;
        if (!(tty.c_lflag & ICANON))
            flags |= (tty.c_lflag & ISIG) ? EM_CBREAK : EM_RAW;
        if (tty.c_lflag & ECHO) flags |= EM_ECHO;
        if ((tty.c_iflag & ICRNL) && (tty.c_oflag & OPOST)
                && (tty.c_oflag & ONLCR)) flags |= EM_CRMOD;
        if (!(tty.c_cflag & PARENB)) flags |= EM_ODDP | EM_EVENP;
        else flags |= (tty.c_cflag & PARODD) ? EM_ODDP : EM_EVENP;
        mem_stn(address, ispeed, 1);
        mem_stn(address + 1, ospeed, 1);
        mem_stn(address + 2, tty.c_cc[VERASE], 1);
        mem_stn(address + 3, tty.c_cc[VKILL], 1);
        mem_stn(address + 4, flags, 2);
        return 0;
    }
    ispeed = mem_ldu(address, 1);
    ospeed = mem_ldu(address + 1, 1);
    flags = mem_ldu(address + 4, 2);
    if (ispeed >= 16 || ospeed >= 16
            || (flags & ~(EM_CBREAK | EM_ECHO | EM_CRMOD | EM_RAW | EM_ODDP | EM_EVENP))) {
        errno = EINVAL;
        return -1;
    }
    if (cfsetispeed(&tty, em_speeds[ispeed]) == -1
            || cfsetospeed(&tty, em_speeds[ospeed]) == -1) return -1;
    tty.c_cc[VERASE] = mem_ldu(address + 2, 1);
    tty.c_cc[VKILL] = mem_ldu(address + 3, 1);
    if (flags & EM_RAW) {
        tty.c_iflag &= ~(IGNBRK | BRKINT | PARMRK | ISTRIP | INLCR | IGNCR | ICRNL | IXON);
        tty.c_oflag &= ~OPOST;
        tty.c_lflag &= ~(ECHO | ECHONL | ICANON | ISIG | IEXTEN);
        tty.c_cflag &= ~(CSIZE | PARENB);
        tty.c_cflag |= CS8;
    } else {
        tty.c_lflag |= ISIG;
        if (flags & EM_CBREAK) tty.c_lflag &= ~ICANON;
        else tty.c_lflag |= ICANON;
        if (flags & EM_ECHO) tty.c_lflag |= ECHO;
        else tty.c_lflag &= ~ECHO;
        if (flags & EM_CRMOD) {
            tty.c_iflag |= ICRNL;
            tty.c_oflag |= OPOST | ONLCR;
        } else {
            tty.c_iflag &= ~ICRNL;
            tty.c_oflag &= ~ONLCR;
        }
        if ((flags & (EM_ODDP | EM_EVENP)) == EM_ODDP) {
            tty.c_cflag |= PARENB | PARODD;
        } else if ((flags & (EM_ODDP | EM_EVENP)) == EM_EVENP) {
            tty.c_cflag |= PARENB;
            tty.c_cflag &= ~PARODD;
        } else {
            tty.c_cflag &= ~PARENB;
        }
    }
    if (flags & (EM_CBREAK | EM_RAW)) {
        tty.c_cc[VMIN] = 1;
        tty.c_cc[VTIME] = 0;
    }
    return tcsetattr(fd, request == EM_TIOCSETP ? TCSAFLUSH : TCSANOW, &tty);
#endif
}
