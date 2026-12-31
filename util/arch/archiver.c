/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 */
/* ar - archiver        Author: Michiel Huisjes */
/* Made into arch/aal by Ceriel Jacobs
 */

/*
 * Usage: [arch|aal] [qdprtx][vlcu] archive [file] ...
 * possible key
 *    d: delete
 *    p: print named files
 *    q: append
 *    r: replace (append when not in archive)
 *    t: print contents of archive
 *    x: extract
 * possible args
 *    c: don't give "create" message
 *    u: replace only if dated later than member in archive
 *    v: verbose
 #ifdef DISTRIBUTION
 *    D: make distribution: use distr_time, uid=2, gid=2, mode=0644
 #endif
 #ifdef AAL
 *    s: ignored; for compatibility with GNU ar (says to build index table)
 *    F: read member names from one file, one name per line
 #endif
 */

#include <fcntl.h>
#include <errno.h>
#include <limits.h>
#include <stdint.h>
#include <stdlib.h>
#include <time.h>
#include <stdio.h>
#include <stdbool.h>
#include <string.h>
#include <sys/types.h>
#include <sys/stat.h>
#include <signal.h>
#include "system.h"
#include "object.h"
#include "arch.h"
#include "ranlib.h"

/* UNIX specific */
#if !defined(_WIN32)                                                                               \
    && (defined(__unix__) || defined(__unix) || (defined(__APPLE__) && defined(__MACH__)))
#ifndef unix
#define unix
#endif
#endif

#ifdef unix
#include <unistd.h>
#else
#define getuid() 0
#define getgid() 0
#endif

#ifdef AAL
#include "out.h"
#define MAGIC_NUMBER AALMAG
long offset;
struct ranlib* tab;
unsigned int tnum = 0;
char* tstrtab;
unsigned int tssiz = 0;
unsigned int tabsz, strtabsz;
#else
#define MAGIC_NUMBER ARMAG
#endif

#define odd(nr) (nr & 01)
#define even(nr) (odd(nr) ? nr + 1 : nr)

#define READ 0
#define APPEND 2
#define CREATE 1

#define MEMBER struct ar_hdr

#define NIL_PTR ((char*)0)
#define NIL_MEM ((MEMBER*)0)
#define NIL_LONG ((long*)0)

#define IO_SIZE (10 * 1024)

/* Keep the signed 32-bit archive date, even when the host time is wider. */
static long archive_date(time_t when)
{
	long double seconds = when;

	if (seconds < INT32_MIN)
		return INT32_MIN;
	if (seconds > INT32_MAX)
		return INT32_MAX;
	return (long)seconds;
}

#define equal(str1, str2) (!strncmp((str1), (str2), AR_NAME_MAX))

bool verbose;
bool app_fl;
bool ex_fl;
bool show_fl;
/* print files found in archive. */
bool pr_fl;
bool u_fl;
bool rep_fl;
bool del_fl;
bool nocr_fl;
bool local_fl;
#ifdef DISTRIBUTION
bool distr_fl;
time_t distr_time;
#endif

#ifndef S_ISUID
#define S_ISUID 0
#endif
#ifndef S_ISGID
#define S_ISGID 0
#endif

#define MODE_COUNT 11

char io_buffer[IO_SIZE];

char* progname;

char* temp_arch;

void do_object(FILE* f, long size);
void do_names(struct outhead* headp);
void enter_name(struct outname* namep);
#ifdef AAL
static long prepare_symdef(void);
static void write_symdef(FILE* ar, long size);
#endif

void error(bool quit, char* str1, char* str2);
FILE* open_archive(char* name, int mode);
void catch (int param);
MEMBER* get_member(FILE*, long*);
void get(int argc, char* argv[]);
bool add(char* name, FILE* dst, const MEMBER* existing, char* mess);
void extract(FILE* ar, MEMBER* member);
void copy_member(MEMBER* member, FILE* from, FILE* to, bool extracting);
char* get_mode(int mode);
void wr_fatal(void);
void rd_fatal(void);
void mwrite(FILE* f, void* address, size_t bytes);
void show(char* s, char* name);

/* Conversion utilities. */
static mode_t ar2mode(short mode);
static short mode2ar(mode_t mode);

/** Maps an AR mode to the current system mode. */
struct modemap
{
	short ar_mode;
	mode_t mode;
};

/** Mapping table to map an AR mode to a system mode. */
static const struct modemap armodes[MODE_COUNT]
    = { { AR_IRUSR, S_IRUSR }, { AR_IWUSR, S_IWUSR }, { AR_IXUSR, S_IXUSR },

	    { AR_IRGRP, S_IRGRP }, { AR_IWGRP, S_IWGRP }, { AR_IXGRP, S_IXGRP },

	    { AR_IROTH, S_IROTH }, { AR_IWOTH, S_IWOTH }, { AR_IXOTH, S_IXOTH },

	    { AR_ISUID, S_ISUID }, { AR_ISGID, S_ISGID } };

/** Convert an "ar" mode to a system specific
 *  mode.
 */
static mode_t ar2mode(short mode)
{
	int i;
	mode_t result = 0;
	for (i = 0; i < MODE_COUNT; i++)
	{
		if (mode & armodes[i].ar_mode)
		{
			result = result | armodes[i].mode;
		}
	}
	return result;
}

/** Convert a system specified mode to
 *  an ar compatible mode.
 */
static short mode2ar(mode_t mode)
{
	int i;
	short result = 0;
	for (i = 0; i < MODE_COUNT; i++)
	{
		if (mode & armodes[i].mode)
		{
			result = result | armodes[i].ar_mode;
		}
	}
	return result;
}

static void usage(void)
{
#ifdef AAL
	error(true, "usage: %s [qdprtx][vcuFs] archive [file ... | member-list]\n", progname);
#else
	error(true, "usage: %s [qdprtxl][vc] archive [file] ...\n", progname);
#endif
}

#ifdef AAL
/* Expand the complete list before opening or changing an archive. Keep the
 * strings in one owned buffer: get() replaces consumed argv entries with "".
 * F is explicit, so ordinary filenames beginning with @ remain literal. */
static char** read_member_list(char* name, char* original[], int* argc, char** contents)
{
	FILE* list = fopen(name, "rb");
	char* buffer = NULL;
	char** arguments = NULL;
	const char* reason = NULL;
	size_t capacity = 4096;
	size_t used = 0;
	size_t count = 0;
	size_t start = 0;
	size_t i;
	int ch;
	int argument;

	if (!list)
	{
		reason = "cannot open member list";
		goto failure;
	}
	buffer = malloc(capacity);
	if (!buffer)
	{
		reason = "out of memory reading member list";
		goto failure;
	}
	while ((ch = fgetc(list)) != EOF)
	{
		if (ch == '\0')
		{
			reason = "NUL byte in member list";
			goto failure;
		}
		if (used == capacity - 1)
		{
			char* grown;
			if (capacity > (size_t)-1 / 2)
			{
				reason = "member list is too large";
				goto failure;
			}
			capacity *= 2;
			grown = realloc(buffer, capacity);
			if (!grown)
			{
				reason = "out of memory reading member list";
				goto failure;
			}
			buffer = grown;
		}
		buffer[used++] = (char)ch;
	}
	if (ferror(list))
	{
		reason = "cannot read member list";
		goto failure;
	}
	if (fclose(list) != 0)
	{
		list = NULL;
		reason = "cannot close member list";
		goto failure;
	}
	list = NULL;
	buffer[used] = '\0';

	for (i = 0; i < used; i++)
	{
		if (buffer[i] == '\n')
		{
			size_t end = i;
			if (end > start && buffer[end - 1] == '\r')
				end--;
			if (end == start)
			{
				reason = "empty entry in member list";
				goto failure;
			}
			buffer[end] = buffer[i] = '\0';
			count++;
			start = i + 1;
		}
	}
	if (start < used)
		count++; /* The final filename need not end with a newline. */
	if (count > INT_MAX - 3 || count > (size_t)-1 / sizeof(char*) - 4)
	{
		reason = "too many member names";
		goto failure;
	}
	arguments = malloc((count + 4) * sizeof(char*));
	if (!arguments)
	{
		reason = "out of memory expanding member list";
		goto failure;
	}
	for (argument = 0; argument < 3; argument++)
		arguments[argument] = original[argument];
	for (i = 0; i < used;)
	{
		if (buffer[i] == '\0')
		{
			i++;
			continue;
		}
		arguments[argument++] = buffer + i;
		while (i < used && buffer[i] != '\0')
			i++;
	}
	arguments[argument] = NULL;
	*argc = argument;
	*contents = buffer;
	return arguments;

failure:
	if (list)
		fclose(list);
	free(arguments);
	free(buffer);
	fprintf(stderr, "%s: %s: %s\n", progname, reason, name);
	exit(EXIT_FAILURE);
}
#endif

/* Extract up to AR_NAME_MAX bytes of a path's final component without
 * overflowing a fixed host path buffer on long paths. */
static void member_basename(const char* str, char dst[AR_NAME_MAX + 1])
{
	const char* end;
	const char* start;
	size_t len;

	if (str == NULL || *str == '\0')
	{
		dst[0] = '.';
		dst[1] = '\0';
		return;
	}
	end = str + strlen(str) - 1;
	while (end > str && (*end == '/' || *end == '\\'))
		end--;
	if (end == str && (*end == '/' || *end == '\\'))
	{
		dst[0] = *end;
		dst[1] = '\0';
		return;
	}
	if (*end == ':')
	{
		start = str;
	}
	else
	{
		start = end;
		while (start > str && start[-1] != '/' && start[-1] != '\\' && start[-1] != ':')
			start--;
	}
	len = (size_t)(end - start) + 1;
	if (len > AR_NAME_MAX)
		len = AR_NAME_MAX;
	memcpy(dst, start, len);
	dst[len] = '\0';
}

/*VARARGS2*/
void error(bool quit, char* str1, char* str2)
{
	if (str2)
		fprintf(stderr, str1, str2);
	else
		fputs(str1, stderr);
	if (quit)
	{
		if (temp_arch)
			remove(temp_arch);
		exit(1);
	}
}

/** Opens the specified archive. */
FILE* open_archive(char* name, int mode)
{
	unsigned short magic = 0;
	FILE* file = NULL;

	if (mode == CREATE)
	{
		file = fopen(name, "wb+");
		if (file == NULL)
			error(true, "cannot create %s\n", name);
		magic = MAGIC_NUMBER;
		wr_int2(file, magic);
		return file;
	}

	file = fopen(name, "rb");
	if (file == NULL)
	{
		/* mode APPEND and files does not exist. */
		if (mode == APPEND)
		{
			fclose(open_archive(name, CREATE));
			if (!nocr_fl)
				error(false, "creating %s\n", name);
			return open_archive(name, APPEND);
		}
		error(true, "cannot open %s\n", name);
	}
	else
	/* file already exists, simply open it for appending */
	{
		if (mode == APPEND)
		{
			fclose(file);
			file = fopen(name, "a+b");
			if (file == NULL)
				error(true, "cannot open %s\n", name);
		}
	}
	fseek(file, 0, SEEK_SET);
	magic = rd_unsigned2(file);
	if (magic != AALMAG && magic != ARMAG)
		error(true, "%s is not in ar format\n", name);

	return file;
}

void catch (int param)
{
	if (temp_arch)
		remove(temp_arch);
	exit(2);
}

int main(int argc, char* argv[])
{
	char* ptr;
	int needs_arg = 0;
#ifdef AAL
	bool member_list = false;
	char* member_contents = NULL;
	char** member_arguments = NULL;
#endif

	progname = argv[0];

	if (argc < 3)
		usage();

	for (ptr = argv[1]; *ptr; ptr++)
	{
		switch (*ptr)
		{
			case 't':
				show_fl = true;
				break;
			case 'v':
				verbose = true;
				break;
			case 'x':
				ex_fl = true;
				break;
			case 'q':
				needs_arg = 1;
				app_fl = true;
				break;
			case 'c':
				nocr_fl = true;
				break;
			case 'u':
				u_fl = true;
				break;
			case 'p':
				needs_arg = 1;
				pr_fl = true;
				break;
			case 'd':
				needs_arg = 1;
				del_fl = true;
				break;
			case 'r':
				needs_arg = 1;
				rep_fl = true;
				break;
#ifdef DISTRIBUTION
			case 'D':
				distr_fl = true;
				break;
#endif
#ifdef AAL
			case 's':
				break;
			case 'F':
				member_list = true;
				break;
#endif
			default:
				usage();
		}
	}

#ifdef AAL
	if (member_list)
	{
		if (argc != 4)
		{
			fprintf(stderr, "%s: F requires exactly one member list argument\n", progname);
			exit(EXIT_FAILURE);
		}
		member_arguments = read_member_list(argv[3], argv, &argc, &member_contents);
		argv = member_arguments;
	}
#endif
	if (needs_arg && argc <= 3)
	{
#ifdef AAL
		if (member_list)
		{
			free(member_arguments);
			free(member_contents);
			fprintf(stderr, "%s: empty member list for this operation\n", progname);
			exit(EXIT_FAILURE);
		}
#endif
		usage();
	}
#ifdef DISTRIBUTION
	if (distr_fl)
	{
		static struct stat statbuf;

		stat(progname, &statbuf);
		distr_time = statbuf.st_mtime;
	}
#endif
	if (app_fl + ex_fl + del_fl + rep_fl + show_fl + pr_fl != 1)
		usage();

	if (u_fl && !rep_fl)
		usage();

	if (rep_fl || del_fl
#ifdef AAL
	    || app_fl
#endif
	)
	{
		temp_arch = sys_maketempfile("aal", "dat");
		if (!temp_arch)
		{
			fprintf(stderr, "%s: cannot create temporary file in %s: %s\n",
				progname, sys_gettmpdir(), strerror(errno));
			exit(EXIT_FAILURE);
		}
	}
#ifdef AAL
	tab = (struct ranlib*)malloc(512 * sizeof(struct ranlib));
	tstrtab = malloc(4096);
	if (!tab || !tstrtab)
		error(true, "Out of core\n", NULL);
	tabsz = 512;
	strtabsz = 4096;
#endif

	if (pr_fl)
		sys_setbinarymode(stdout);
	signal(SIGINT, catch);
	get(argc, argv);
	if (pr_fl && fflush(stdout) == EOF)
		wr_fatal();

#ifdef AAL
	free(member_arguments);
	free(member_contents);
#endif
	return 0;
}

/* The member size excludes its even-byte alignment pad. Check the
 * absolute position before adding either part on hosts with 32-bit long. */
static long member_end(long start, long size)
{
	if (size < 0)
		error(true, "archive has member with negative size\n", NULL);
	if (start < 0 || size > LONG_MAX - start - (size & 1))
		error(true, "archive member outside host file offsets\n", NULL);
	return start + size + (size & 1);
}

#ifdef AAL
/* The temporary archive starts without the final magic and symbol index. */
static void advance_offset(long size)
{
	if (offset > LONG_MAX - AR_TOTAL)
		error(true, "archive header outside host file offsets\n", NULL);
	offset = member_end(offset + AR_TOTAL, size);
}
#endif

static void seek_archive(FILE* f, long position)
{
	if (fseek(f, position, SEEK_SET) != 0)
		error(true, "cannot seek in archive\n", NULL);
}

/* Return the member and the position of the following header. */
MEMBER* get_member(FILE* f, long* next)
{
	static MEMBER member;

again:
	if (rd_arhdr(f, &member) == 0)
		return NIL_MEM;
	*next = member_end(ftell(f), member.ar_size);
	if (equal(SYMDEF, member.ar_name))
	{
		seek_archive(f, *next);
		goto again;
	}
	return &member;
}

void get(int argc, char* argv[])
{
	MEMBER* member;
	FILE* ar_f;
	int i = 0;
	char buffer[AR_NAME_MAX + 1];
	size_t read_chars;
	FILE* temp_fd = NULL;
	long next;

	ar_f = open_archive(argv[2], (show_fl || pr_fl || ex_fl) ? READ : APPEND);
	if (rep_fl || del_fl
#ifdef AAL
	    || app_fl
#endif
	)
		temp_fd = open_archive(temp_arch, CREATE);
	while ((member = get_member(ar_f, &next)) != NIL_MEM)
	{
		if (argc > 3)
		{
			for (i = 3; i < argc; i++)
			{
				if (argv[i][0] == '\0')
					continue;
				member_basename(argv[i], buffer);
				if (equal(buffer, member->ar_name))
					break;
			}
			if (i == argc || app_fl)
			{
				if (rep_fl || del_fl
#ifdef AAL
				    || app_fl
#endif
				)
				{
#ifdef AAL
					if (i != argc)
					{
						printf("%s: already in archive\n", argv[i]);
						argv[i] = "";
					}
#endif
					wr_arhdr(temp_fd, member);
					copy_member(member, ar_f, temp_fd, false);
				}
				else
				{
#ifndef AAL
					if (app_fl && i != argc)
					{
						printf("%s: already in archive\n", argv[i]);
						argv[i] = "";
					}
#endif
					seek_archive(ar_f, next);
				}
				continue;
			}
		}
		if (ex_fl || pr_fl)
			extract(ar_f, member);
		else
		{
			if (rep_fl)
			{
				if (!add(argv[i], temp_fd, member, "r - %s\n"))
				{
					wr_arhdr(temp_fd, member);
					copy_member(member, ar_f, temp_fd, false);
				}
			}
			else if (show_fl)
			{
				char buf[sizeof(member->ar_name) + 2];
				char *p = buf, *q = member->ar_name;

				while (q <= &member->ar_name[sizeof(member->ar_name) - 1] && *q)
				{
					*p++ = *q++;
				}
				*p++ = '\n';
				*p = '\0';
				if (verbose)
				{
					char* mode = get_mode(member->ar_mode);
					time_t datet = member->ar_date;
					const char* date = (long double)datet == member->ar_date ? ctime(&datet) : NULL;

					printf("%s%3u/%u%7ld ", mode, (unsigned)(member->ar_uid & 0377),
					    (unsigned)(member->ar_gid & 0377), member->ar_size);
					if (date)
						printf("%.12s %.4s %s", date + 4, date + 20, buf);
					else
						printf("seconds %ld %s", member->ar_date, buf);
				}
				else
					printf("%s", buf);
			}
			else if (del_fl)
			{
				show("d - %s\n", member->ar_name);
			}
			seek_archive(ar_f, next);
		}
		if (argc > 3)
			argv[i] = "";
	} /* end while */

	if (argc > 3)
	{
		for (i = 3; i < argc; i++)
			if (argv[i][0] != '\0')
			{
#ifndef AAL
				if (app_fl)
					add(argv[i], ar_f, NULL, "a - %s\n");
				else
#endif
				    if (rep_fl
#ifdef AAL
				        || app_fl
#endif
				    )
					add(argv[i], temp_fd, NULL, "a - %s\n");
				else
				{
					printf("%s: not found\n", argv[i]);
				}
			}
	}

	if (rep_fl || del_fl
#ifdef AAL
	    || app_fl
#endif
	)
	{
		signal(SIGINT, SIG_IGN);
		fclose(ar_f);
		if (fclose(temp_fd) != 0)
			wr_fatal();
#ifdef AAL
		/* Reject an unrepresentable index before truncating the original. */
		long index_size = prepare_symdef();
#endif
		ar_f = open_archive(argv[2], CREATE);
		temp_fd = open_archive(temp_arch, APPEND);
#ifdef AAL
		write_symdef(ar_f, index_size);
#endif
		while ((read_chars = fread(io_buffer, 1, IO_SIZE, temp_fd)) > 0)
			mwrite(ar_f, io_buffer, read_chars);
		fclose(temp_fd);
		remove(temp_arch);
	}
	fclose(ar_f);
}

/** Add an entry into the archive.
 *
 *  @param[in] name path specification of the file to add.
 *  @param[in] dst Archive receiving the member.
 *  @param[in] existing Header of the member being replaced, or NULL for a new member.
 *  @return Whether a new member was written.
 *
 */
bool add(char* name, FILE* dst, const MEMBER* existing, char* mess)
{
	MEMBER member;
	size_t read_chars;
	struct stat status;
	char buffer[AR_NAME_MAX + 1];
	FILE* src_fd = NULL;

	if (stat(name, &status) < 0)
	{
		error(false, "cannot find %s\n", name);
		return false;
	}
	else if (S_ISDIR(status.st_mode))
	{
		error(false, "%s is a directory (ignored)\n", name);
		return false;
	}
	else if (u_fl && existing && archive_date(status.st_mtime) <= existing->ar_date)
	{
		return false;
	}
	else if (status.st_size < 0 || status.st_size > INT32_MAX)
	{
		error(true, "archive member exceeds signed 32-bit size\n", NULL);
	}
	else if ((src_fd = fopen(name, "rb")) == NULL)
	{
		error(false, "cannot open %s\n", name);
		return false;
	}

	member_basename(name, buffer);
	memset(member.ar_name, '\0', sizeof(member.ar_name));
	memcpy(member.ar_name, buffer, strlen(buffer));
	member.ar_uid = status.st_uid;
	member.ar_gid = status.st_gid;
	member.ar_mode = mode2ar(status.st_mode);
	member.ar_date = archive_date(status.st_mtime);
	member.ar_size = status.st_size;
#ifdef DISTRIBUTION
	if (distr_fl)
	{
		member.ar_uid = 2;
		member.ar_gid = 2;
		member.ar_mode = AR_IUSR | AR_IWUSR | AR_IRGRP | AR_IROTH;
		member.ar_date = archive_date(distr_time);
	}
#endif
	wr_arhdr(dst, &member);
#ifdef AAL
	do_object(src_fd, member.ar_size);
	seek_archive(src_fd, 0L);
	advance_offset(member.ar_size);
#endif
	while (status.st_size > 0)
	{
		size_t x = IO_SIZE;

		read_chars = x;
		if ((size_t)status.st_size < x)
		{
			x = status.st_size;
			read_chars = x;
			status.st_size = 0;
			x = even(x);
		}
		else
			status.st_size -= x;
		if (fread(io_buffer, 1, read_chars, src_fd) != read_chars)
		{
			error(true, "%s seems to shrink\n", name);
			return false;
		}
		/* The alignment byte must not reuse data from a preceding read. */
		if (x > read_chars)
			io_buffer[read_chars] = '\0';
		mwrite(dst, io_buffer, x);
	}

	if (verbose)
		show(mess, member.ar_name);
	fclose(src_fd);
	return true;
}

/** Extract an archive entry pointed to by member to
 *  either standard output or to a file.
 *
 */
void extract(FILE* ar, MEMBER* member)
{
	FILE* file = stdout;
	char buf[sizeof(member->ar_name) + 1];

	memcpy(buf, member->ar_name, sizeof(member->ar_name));
	buf[sizeof(member->ar_name)] = 0;
	if (pr_fl == false)
	{
		file = fopen(buf, "wb");
		if (file == NULL)
		{
			error(false, "cannot create %s\n", buf);
			file = NULL;
		}
	};

	if (verbose)
	{
		if (pr_fl == false)
			show("x - %s\n", buf);
		else
			show("\n<%s>\n\n", buf);
	}

	copy_member(member, ar, file, true);

	if (pr_fl == false && file != NULL)
	{
		if (fclose(file) != 0)
			wr_fatal();
		chmod(buf, ar2mode(member->ar_mode));
	}
}

void copy_member(MEMBER* member, FILE* from, FILE* to, bool extracting)
{
	size_t rest;
	long mem_size = member->ar_size;
	bool is_odd = odd(mem_size) ? true : false;

#ifdef AAL
	if (!extracting)
	{
		long pos = ftell(from);

		do_object(from, mem_size);
		advance_offset(mem_size);
		seek_archive(from, pos);
	}
#endif
	do
	{
		rest = mem_size > (long)IO_SIZE ? IO_SIZE : (size_t)mem_size;
		if (fread(io_buffer, 1, rest, from) != rest)
		{
			char buf[sizeof(member->ar_name) + 1];

			memcpy(buf, member->ar_name, sizeof(member->ar_name));
			buf[sizeof(member->ar_name)] = 0;
			error(true, "read error on %s\n", buf);
		}
		if (to != NULL)
			mwrite(to, io_buffer, rest);
		mem_size -= (long)rest;
	} while (mem_size > 0L);

	if (is_odd)
	{
		if (fseek(from, 1L, SEEK_CUR) != 0)
			error(true, "cannot skip archive padding\n", NULL);
		if ((to != NULL) && (extracting == false))
		{
			/* Seeking past EOF does not write a final member's padding. */
			char padding = '\0';
			mwrite(to, &padding, 1);
		}
	}
}

char* get_mode(int mode)
{
	static char mode_buf[11];
	int tmp = mode;
	int i;

	mode_buf[9] = ' ';
	for (i = 0; i < 3; i++)
	{
		mode_buf[i * 3] = (tmp & AR_IRUSR) ? 'r' : '-';
		mode_buf[i * 3 + 1] = (tmp & AR_IWUSR) ? 'w' : '-';
		mode_buf[i * 3 + 2] = (tmp & AR_IXUSR) ? 'x' : '-';
		tmp <<= 3;
	}
	if (mode & AR_ISUID)
		mode_buf[2] = 's';
	if (mode & AR_ISGID)
		mode_buf[5] = 's';
	return mode_buf;
}

void wr_fatal(void)
{
	error(true, "write error\n", NULL);
}

void rd_fatal(void)
{
	error(true, "read error\n", NULL);
}

void mwrite(FILE* f, void* address, size_t bytes)
{
	if (fwrite(address, 1, bytes, f) != bytes)
		error(true, "write error\n", NULL);
}

void show(char* s, char* name)
{
	MEMBER x;
	char buf[sizeof(x.ar_name) + 1];
	char *p = buf, *q = name;

	while (q <= &name[sizeof(x.ar_name) - 1] && *q)
		*p++ = *q++;
	*p++ = '\0';
	printf(s, buf);
}

#ifdef AAL
/* rd_arhdr and rd_ranlib both decode signed 32-bit fields. Offsets in
 * the temporary member stream exclude the magic and the entire index.
 * Include the internal string pad when relocating them, even on LP64. */
static long prepare_symdef(void)
{
	uint64_t size;
	long delta;
	unsigned int i;

	if (!tnum)
	{
		if (offset > LONG_MAX - 2)
			error(true, "archive outside host file offsets\n", NULL);
		return 0;
	}
	size = 8 + (uint64_t)tnum * SZ_RAN + tssiz + (tssiz & 1);
	if (size > INT32_MAX - 2 - AR_TOTAL)
		error(true, "archive symbol index too large\n", NULL);
	delta = 2 + AR_TOTAL + (long)size;
	for (i = 0; i < tnum; i++)
	{
		if (tab[i].ran_pos > INT32_MAX - delta)
			error(true, "archive symbol position exceeds signed 32-bit range\n", NULL);
		tab[i].ran_pos += delta;
	}
	if (offset > LONG_MAX - delta)
		error(true, "archive outside host file offsets\n", NULL);
	if (odd(tssiz))
		tstrtab[tssiz++] = '\0';
	return (long)size;
}

/*
 * Write out the ranlib table: first 4 bytes telling how many ranlib structs
 * there are, followed by the ranlib structs,
 * then 4 bytes giving the size of the string table, followed by the string
 * table itself.
 */
static void write_symdef(FILE* ar, long size)
{
	size_t i;
	time_t time_value;
	MEMBER arbuf;

	if (!size)
		return;
	for (i = 0; i < sizeof(arbuf.ar_name); i++)
		arbuf.ar_name[i] = '\0';
	strcpy(arbuf.ar_name, SYMDEF);
	arbuf.ar_size = size;
	time(&time_value);
	arbuf.ar_date = archive_date(time_value);
	arbuf.ar_uid = getuid();
	arbuf.ar_gid = getgid();
	arbuf.ar_mode = AR_IRUSR | AR_IRGRP | AR_IROTH;
#ifdef DISTRIBUTION
	if (distr_fl)
	{
		arbuf.ar_uid = 2;
		arbuf.ar_gid = 2;
		arbuf.ar_date = archive_date(distr_time);
	}
#endif
	wr_arhdr(ar, &arbuf);
	wr_int4(ar, (long)tnum);
	wr_ranlib(ar, tab, (long)tnum);
	wr_int4(ar, (long)tssiz);
	wr_bytes(ar, tstrtab, (long)tssiz);
}

/*
 * Return whether the bytes in `buf' form a good object header.
 * The header is put in `headp'.
 */
int is_outhead(struct outhead* headp)
{
	return !BADMAGIC(*headp) && headp->oh_nname != 0;
}

void do_object(FILE* f, long size)
{
	struct outhead headbuf;
	uint64_t char_off;

	if (size < SZ_HEAD)
	{
		/* It can't be an object file. */
		return;
	}
	/*
	 * Read a header to see if it is an object file.
	 */
	if (!rd_fdopen(f))
	{
		rd_fatal();
	}
	rd_ohead(&headbuf);
	if (!is_outhead(&headbuf))
	{
		return;
	}
	char_off = (uint64_t)SZ_HEAD
	    + (uint64_t)headbuf.oh_nsect * SZ_SECT
	    + headbuf.oh_nemit
	    + (uint64_t)headbuf.oh_nrelo * SZ_RELO
	    + (uint64_t)headbuf.oh_nname * SZ_NAME;
	if (char_off > (uint64_t)size || headbuf.oh_nchar > (uint64_t)size - char_off)
	{
		rd_fatal();
	}
	do_names(&headbuf);
}

/*
 * First skip the names and read in the string table, then seek back to the
 * name table and read and write the names one by one. Update the ranlib table
 * accordingly.
 */
void do_names(struct outhead* headp)
{
	char* strings = NULL;
	int nnames = headp->oh_nname;
#define NNAMES 100
	struct outname namebuf[NNAMES];
	uint64_t char_off = (uint64_t)OFF_CHAR(*headp);
	size_t nchar;

	if ((strings = malloc(headp->oh_nchar ? (size_t)headp->oh_nchar : 1)) == NULL)
	{
		error(true, "string table too big\n", NULL);
	}
	nchar = (size_t)headp->oh_nchar;
	rd_string(strings, headp->oh_nchar);
	while (nnames)
	{
		int i = nnames >= NNAMES ? NNAMES : nnames;
		struct outname* p = namebuf;

		nnames -= i;
		rd_name(namebuf, i);
		while (i--)
		{
			uint64_t foff;
			size_t off;
			if (p->on_foff == (long)0)
			{
				p++;
				continue; /* An unrecognizable name. */
			}
			foff = (uint64_t)(unsigned long)p->on_foff;
			if (foff < char_off || foff - char_off >= nchar)
			{
				free(strings);
				error(true, "invalid symbol name\n", NULL);
			}
			off = (size_t)(foff - char_off);
			if (memchr(strings + off, '\0', nchar - off) == NULL)
			{
				free(strings);
				error(true, "invalid symbol name\n", NULL);
			}
			p->on_mptr = strings + off;
			/*
			 * Only enter names that are exported and are really
			 * defined. Also enter common names. Note, that
			 * this might cause problems when the name is really
			 * defined in a later file, with a value != 0.
			 * However, this problem also exists on the Unix
			 * ranlib archives.
			 */
			if ((p->on_type & S_EXT) && (p->on_type & S_TYP) != S_UND)
				enter_name(p);
			p++;
		}
	}
	free(strings);
}

void enter_name(struct outname* namep)
{
	char* cp;

	if (tnum >= tabsz)
	{
		if (tabsz >= INT32_MAX / SZ_RAN || (uint64_t)tabsz + 512 > SIZE_MAX / sizeof(*tab))
			error(true, "archive symbol index too large\n", NULL);
		tab = realloc(tab, (tabsz += 512) * sizeof(*tab));
		if (!tab)
			error(true, "Out of core\n", NULL);
	}
	tab[tnum].ran_off = tssiz;
	tab[tnum].ran_pos = offset;

	for (cp = namep->on_mptr;; cp++)
	{
		if (tssiz >= strtabsz)
		{
			if (strtabsz > INT32_MAX - 4096)
				error(true, "archive symbol index too large\n", NULL);
			tstrtab = realloc(tstrtab, (strtabsz += 4096));
			if (!tstrtab)
				error(true, "string table overflow\n", NULL);
		}
		tstrtab[tssiz++] = *cp;
		if (!*cp)
			break;
	}
	tnum++;
}
#endif /* AAL */
