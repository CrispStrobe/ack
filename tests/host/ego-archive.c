/* Exercise EGO's real reader with small files and injected host I/O. */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <stdarg.h>
#include <string.h>
#include <limits.h>

static long position_base;
static int tell_calls, seek_calls, fail_tell, fail_seek, fail_read;

static long test_ftell(FILE* f)
{
	long pos = ftell(f);
	if (++tell_calls == fail_tell || pos < 0 || pos > LONG_MAX - position_base)
		return -1L;
	return pos + position_base;
}

static int test_fseek(FILE* f, long pos, int whence)
{
	if (++seek_calls == fail_seek)
		return -1;
	if (whence == SEEK_SET)
	{
		if (pos < position_base)
			return -1;
		pos -= position_base;
	}
	return fseek(f, pos, whence);
}

static size_t test_fread(void* data, size_t size, size_t count, FILE* f)
{
	return fail_read ? 0 : fread(data, size, count, f);
}

static int test_ferror(FILE* f)
{
	return fail_read || ferror(f);
}

#define ftell test_ftell
#define fseek test_fseek
#define fread test_fread
#define ferror test_ferror
#ifndef IC_LIB_SOURCE
#define IC_LIB_SOURCE "../../util/ego/ic/ic_lib.c"
#endif
#include IC_LIB_SOURCE
#undef ftell
#undef fseek
#undef fread
#undef ferror

short tabval;
offset tabval2;
char string[IDL + 1];
int linecount;
char* filename;

NORETURN void error(const char* fmt, ...)
{
	va_list args;
	va_start(args, fmt);
	fputs("EGO archive: ", stderr);
	vfprintf(stderr, fmt, args);
	fputc('\n', stderr);
	va_end(args);
	exit(1);
}

proc_p proclookup(const char* name, int status)
{
	static struct proc pending, defined;
	(void)status;
	defined.p_flags1 = PF_BODYSEEN;
	if (!strcmp(name, "wanted"))
		return &pending;
	return !strcmp(name, "defined") ? &defined : NULL;
}

dblock_p symlookup(const char* name, int status)
{
	static struct dblock pending, defined;
	(void)status;
	pending.d_pseudo = DUNKNOWN;
	defined.d_pseudo = DROM;
	if (!strcmp(name, "wanted_data") || !strcmp(name, ".255") || !strcmp(name, ".40000")
	    || !strcmp(name, ".65535"))
		return &pending;
	return !strcmp(name, "defined_data") ? &defined : NULL;
}

static long physical_size(FILE* f)
{
	long pos = ftell(f), size;
	if (pos < 0 || fseek(f, 0, SEEK_END) != 0)
		error("probe cannot measure file");
	size = ftell(f);
	if (size < 0 || fseek(f, pos, SEEK_SET) != 0)
		error("probe cannot restore file");
	return size;
}

int main(int argc, char* argv[])
{
	FILE* f;
	const char* mode;

	if (argc < 3)
		return 2;
	mode = argv[1];
	if (!strcmp(mode, "header") || !strcmp(mode, "header-read-error"))
	{
		curfile = fopen(argv[2], "rb");
		if (!curfile)
			return 2;
		fail_read = !strcmp(mode, "header-read-error");
		if (read_hdr())
			printf("date %ld size %ld uid %u gid %u mode %u\n", hdr.ar_date, hdr.ar_size,
			    (unsigned char)hdr.ar_uid, (unsigned char)hdr.ar_gid,
			    (unsigned short)hdr.ar_mode);
		else
			puts("eof");
		fclose(curfile);
		return 0;
	}
	if (!strcmp(mode, "boundary"))
	{
		int byte, first, second, tail;
		f = fopen(argv[2], "rb");
		if (!f)
			return 2;
		file_init(f, ARCHIVE, 3L);
		byte = (unsigned char)readchar();
		first = table1();
		second = table1();
		tail = getc(f);
		printf("boundary %d %d %d %d\n", byte, first, second, tail);
		fclose(f);
		return 0;
	}
	if (!strncmp(mode, "tell-", 5))
		fail_tell = atoi(mode + 5);
	else if (!strncmp(mode, "seek-", 5))
		fail_seek = atoi(mode + 5);
	else if (!strcmp(mode, "read-error"))
		fail_read = 1;
	else if (!strcmp(mode, "near-limit"))
	{
		f = fopen(argv[argc - 1], "rb");
		if (!f)
			return 2;
		position_base = LONG_MAX - physical_size(f);
		fclose(f);
		/* An even base keeps the archive's word boundaries unchanged. */
		if (position_base & 1)
			return 2;
	}
	else if (strcmp(mode, "traverse"))
		return 2;

	while ((f = next_file(argc - 1, argv + 1)) != NULL)
	{
		long size = arstate == ARCHIVE ? hdr.ar_size : physical_size(f);
		uint32_t hash = 0;
		long i;
		/* file_init already read the magic. The selected module must have
		 * been rewound, including the MES inspected for its wanted names. */
		for (i = 2; i < size; i++)
			hash = hash * UINT32_C(33) + (unsigned char)readchar();
		if (table1() != ATEOF || table1() != ATEOF)
			error("member EOF is not stable");
		printf("module %.*s %ld %08lx\n", arstate == ARCHIVE ? AR_NAME_MAX : INT_MAX,
		    arstate == ARCHIVE ? hdr.ar_name : filename, size, (unsigned long)hash);
	}
	return 0;
}
