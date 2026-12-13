/*
 * apelod -- convert an absolute ack.out file into a Windows PE32 console
 * executable.
 *
 * This is the output writer for the win32 platform.  It is modelled on
 * aelflod (the ELF writer) and reads the same input: an ack.out file with
 * the segments TEXT, ROM, DATA and BSS, in that order, all occupying
 * contiguous memory and linked to a fixed absolute address.
 *
 * The output is a PE32 (32-bit PE) image for i386 with:
 *
 *   - up to four nonempty sections from the ack segments: .text, .rdata, .data and
 *     .bss, in that order;
 *   - one extra section, .idata, holding the import directory (which the
 *     linker never sees, because only the loader reads it);
 *   - subsystem 3 (console), image base 0x400000, no relocations: the
 *     file loads at its fixed base or not at all;
 *   - an import directory for kernel32.dll.  The imported functions are
 *     discovered from the symbol table: every symbol named __imp_<name>
 *     in .text or .rdata is one IAT slot, and the platform's assembly
 *     code calls it with "call (__imp_<name>)".  The slots must be four
 *     bytes apart and in ascending order, because a PE import address
 *     table is one contiguous run of equally sized pointers:
 *
 *         __imp_GetStdHandle: .space 4
 *         __imp_WriteFile:    .space 4
 *         ...
 *                             .data4 0   (after the last slot)
 *
 * Section alignment is 0x1000 and file alignment 0x200.  The ack
 * segments must already be placed on 0x1000-byte boundaries relative to
 * the image base; led does that when the platform descr passes
 * "-a0:0x1000 -a1:0x1000 -a2:0x1000 -a3:0x1000".
 *
 * There is no relocation table, so the image must load at IMAGE_BASE.
 * The DOS stub is the classic "This program cannot be run in DOS mode"
 * message; nothing but e_lfanew in the DOS header matters to a PE loader.
 */

#define _POSIX_C_SOURCE 200809L
#include <stdlib.h>
#include <stdio.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include <inttypes.h>
#include <limits.h>
#include <unistd.h>
#include <sys/stat.h>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#include <windows.h>
#endif
#include "out.h"

/* Global settings. */

#define IMAGE_BASE 0x00400000u
#define SECT_ALIGNMENT 0x1000u
#define FILE_ALIGNMENT 0x200u

#define DOS_HEADER_SIZE 0x80u /* DOS header plus the DOS stub */
#define PE_OFFSET 0x80u /* e_lfanew */
#define FILE_HEADER_SIZE 20u
#define OPTIONAL_HEADER_SIZE 224u
#define SECTION_HEADER_SIZE 40u
#define NUM_DATA_DIRS 16u

#define IMPORT_DESCRIPTOR_SIZE 20u
#define IAT_ENTRY_SIZE 4u
#define NUM_IMPORT_DLLS 1u

/* Symbol names of the imported functions, as declared by the platform. */

#define IMPORT_PREFIX "__imp_"
#define IMPORT_PREFIX_LEN 6

/* PE file-header characteristics; private names avoid Windows header macros. */

#define ACK_IMAGE_FILE_RELOCS_STRIPPED 0x0001u
#define ACK_IMAGE_FILE_EXECUTABLE_IMAGE 0x0002u
#define ACK_IMAGE_FILE_LINE_NUMS_STRIPPED 0x0004u
#define ACK_IMAGE_FILE_LOCAL_SYMS_STRIPPED 0x0008u
#define ACK_IMAGE_FILE_32BIT_MACHINE 0x0100u

#define ACK_IMAGE_FILE_MACHINE_I386 0x014Cu
#define ACK_IMAGE_SUBSYSTEM_WINDOWS_CUI 3u

/* Section characteristics. */

#define ACK_IMAGE_SCN_CNT_CODE 0x00000020u
#define ACK_IMAGE_SCN_CNT_INITIALIZED_DATA 0x00000040u
#define ACK_IMAGE_SCN_CNT_UNINITIALIZED_DATA 0x00000080u
#define ACK_IMAGE_SCN_MEM_EXECUTE 0x20000000u
#define ACK_IMAGE_SCN_MEM_READ 0x40000000u
#define ACK_IMAGE_SCN_MEM_WRITE 0x80000000u

/* Header and section table of an ack object file. */

static struct outhead outhead;
static struct outsect outsect[S_MAX];
/* Keep on-disk unsigned offsets out of the host's signed long union. */
struct symbol
{
	uint32_t name_offset;
	uint16_t on_type;
	uint16_t on_desc;
	uint32_t on_valu;
};

static struct symbol* outname = NULL;
static char* stringarea;
static uint64_t ack_off_name;
static uint64_t ack_off_char;
static uint64_t inputsize;

static char* outputfile = NULL;
static char* program;

static FILE* input;
static FILE* output;

#define writef(a, b, c) write_bytes((a), (size_t)(b) * (size_t)(c))

static bool verbose = false;

/* Segment numbers understood by apelod. */

enum
{
	TEXT = 0,
	ROM,
	DATA,
	BSS,
	NUM_SEGMENTS
};

/* One imported function, as discovered from the symbol table. */

struct import
{
	char* name; /* name of the function, without the __imp_ prefix */
	uint32_t slot; /* absolute address of its IAT slot */
	uint32_t hintname_rva; /* where its hint/name entry goes */
};

static struct import* imports = NULL;
static int nimports = 0;
static int iat_segment;

/* The output section table. */

enum
{
	S_TEXT = 0,
	S_RDATA,
	S_DATA,
	S_BSS,
	S_IDATA,
	NUM_OUT_SECTIONS
};

struct outsection
{
	const char* name;
	uint32_t rva;
	uint32_t vsize; /* size in memory */
	uint32_t rawsize; /* size in the file, rounded to FILE_ALIGNMENT */
	uint32_t rawoffset; /* offset in the file */
	uint32_t characteristics;
	bool has_data; /* false for .bss */
};

static struct outsection outsection[NUM_OUT_SECTIONS];

/* The import directory, describing the single DLL we link against. */

static const char* const dllname = "kernel32.dll";
static uint32_t int_rva; /* import name table, read by the loader */
static uint32_t iat_rva; /* import address table, patched by the loader */
static uint32_t dllname_rva; /* the DLL's name string */

/* Produce an error message and exit. */

static void fatal(const char* s, ...)
{
	va_list ap;

	fprintf(stderr, "%s: ", program);

	va_start(ap, s);
	vfprintf(stderr, s, ap);
	va_end(ap);

	fprintf(stderr, "\n");

	if (outputfile)
		unlink(outputfile);
	exit(1);
}

/* Widen before arithmetic, and narrow only after validating the result. */

static uint32_t pe32(uint64_t value)
{
	if (value > UINT32_MAX)
		fatal("image layout exceeds PE32 field limits.");
	return (uint32_t)value;
}

static uint32_t align(uint64_t a, uint32_t b)
{
	return pe32((a + b - 1) & ~((uint64_t)b - 1));
}

static void seek_file(FILE* file, uint64_t offset, const char* kind)
{
	if (offset > LONG_MAX)
		fatal("%s offset exceeds the host file-position limit.", kind);
	if (fseek(file, (long)offset, SEEK_SET))
	{
		if (file == output && ferror(file))
			fatal("output write error");
		fatal("%s seek error.", kind);
	}
}

static uint32_t output_position(void)
{
	long position = ftell(output);
	if (position < 0)
		fatal("cannot determine output position.");
	return pe32((uint64_t)position);
}

static void write_bytes(const void* data, size_t count)
{
	if (fwrite(data, 1, count, output) != count)
		fatal("output write error");
}

/* Return the image-relative address of an absolute address. */

static uint32_t rva_of(uint32_t addr)
{
	if (addr < IMAGE_BASE)
		fatal("address 0x%" PRIx32 " is below the image base 0x%" PRIx32 ".", addr,
		    (uint32_t)IMAGE_BASE);
	return addr - IMAGE_BASE;
}

static int follows(struct outsect* pa, struct outsect* pb)
{
	/* return 1 if pa follows pb */

	return (pa->os_base >= align((uint64_t)pb->os_base + pb->os_size, pa->os_lign));
}

/* Writes out 8, 16 and 32 bit values, little-endian. */

static void emit8(unsigned char value)
{
	writef(&value, 1, 1);
}

static void emit16(unsigned short value)
{
	unsigned char buffer[2];

	buffer[1] = (value >> 8) & 0xFF;
	buffer[0] = (value >> 0) & 0xFF;

	writef(buffer, 1, sizeof(buffer));
}

static void emit32(uint32_t value)
{
	unsigned char buffer[4];

	buffer[3] = (value >> 24) & 0xFF;
	buffer[2] = (value >> 16) & 0xFF;
	buffer[1] = (value >> 8) & 0xFF;
	buffer[0] = (value >> 0) & 0xFF;

	writef(buffer, 1, sizeof(buffer));
}

static void emitstr(const char* s)
{
	writef(s, 1, strlen(s));
}

/* Writes n zero bytes. */

static void emitpad(uint32_t n)
{
	static const unsigned char zeros[256] = { 0 };

	while (n > 0)
	{
		uint32_t blocksize = (n > sizeof(zeros)) ? sizeof(zeros) : n;
		writef(zeros, 1, blocksize);
		n -= blocksize;
	}
}

/* Copies the contents of a section from the input stream
 * to the output stream. */

static void emits(struct outsect* section)
{
	char buffer[BUFSIZ];
	uint32_t n = section->os_flen;
	if (!n)
		return;
	seek_file(input, section->os_foff, "input");
	while (n > 0)
	{
		size_t blocksize = (n > sizeof(buffer)) ? sizeof(buffer) : n;
		if (fread(buffer, 1, blocksize, input) != blocksize)
			fatal("input read error.");
		writef(buffer, 1, blocksize);
		n -= (uint32_t)blocksize;
	}
}

/* Macros from modules/src/object/obj.h */
#define Xchar(ch) ((ch)&0377)
#define uget2(c) (Xchar((c)[0]) | ((unsigned)Xchar((c)[1]) << 8))
#define get4(c) (uget2(c) | ((uint32_t)uget2((c) + 2) << 16))

/* Read the ack.out file header. */

static int rhead(FILE* f, struct outhead* head)
{
	char buf[SZ_HEAD], *c;

	if (fread(buf, sizeof(buf), 1, f) != 1)
		return 0;

	c = buf;
	head->oh_magic = uget2(c);
	c += 2;
	head->oh_stamp = uget2(c);
	c += 2;
	head->oh_flags = uget2(c);
	c += 2;
	head->oh_nsect = uget2(c);
	c += 2;
	head->oh_nrelo = uget2(c);
	c += 2;
	head->oh_nname = uget2(c);
	c += 2;
	head->oh_nemit = get4(c);
	c += 4;
	head->oh_nchar = get4(c);
	return 1;
}

/* Read an ack.out section header. */

static int rsect(FILE* f, struct outsect* sect)
{
	char buf[SZ_SECT], *c;

	if (fread(buf, sizeof(buf), 1, f) != 1)
		return 0;

	c = buf;
	sect->os_base = get4(c);
	c += 4;
	sect->os_size = get4(c);
	c += 4;
	sect->os_foff = get4(c);
	c += 4;
	sect->os_flen = get4(c);
	c += 4;
	sect->os_lign = get4(c);
	return 1;
}

/* Validate the declared extents before allocating strings or opening output.
 * The file-position API is long-sized even on LLP64 and wasm32 hosts. */

static void validate_input(void)
{
	uint64_t emit = SZ_HEAD + (uint64_t)outhead.oh_nsect * SZ_SECT;
	uint64_t end;
	long length = -1;
	int i;

	ack_off_name = emit + outhead.oh_nemit + (uint64_t)outhead.oh_nrelo * SZ_RELO;
	ack_off_char = ack_off_name + (uint64_t)outhead.oh_nname * SZ_NAME;
	end = ack_off_char + outhead.oh_nchar;
	if (end > LONG_MAX)
		fatal("object extent exceeds the host file-position limit.");
	if (fseek(input, 0, SEEK_END) || (length = ftell(input)) < 0)
		fatal("input must be a seekable file.");
	inputsize = (uint64_t)length;
	if (end > inputsize)
		fatal("truncated object data.");

	for (i = 0; i < outhead.oh_nsect; i++)
	{
		struct outsect* section = &outsect[i];
		uint64_t file_end = (uint64_t)section->os_foff + section->os_flen;

		if (!section->os_lign || (section->os_lign & (section->os_lign - 1)))
			fatal("segment %d has invalid alignment.", i);
		if ((uint64_t)section->os_base + section->os_size > (UINT64_C(1) << 32))
			fatal("segment %d exceeds the 32-bit address space.", i);
		if (section->os_flen > section->os_size)
			fatal("segment %d has more file data than its memory size.", i);
		if (section->os_flen
		    && (section->os_foff < emit || file_end > ack_off_name))
			fatal("segment %d has file data outside the emitted area.", i);
	}
}

/* Read the already validated symbol table and string area. */

static int rnames(FILE* f)
{
	int i;

	if (outhead.oh_nname == 0)
		return 1;

	seek_file(f, ack_off_name, "symbol table");

	outname = calloc(outhead.oh_nname, sizeof(outname[0]));
	if (outname == NULL)
		fatal("out of memory.");
	for (i = 0; i < outhead.oh_nname; i++)
	{
		char buf[SZ_NAME], *c;
		if (fread(buf, SZ_NAME, 1, f) != 1)
			return 0;
		c = buf;
		outname[i].name_offset = get4(c);
		c += 4;
		outname[i].on_type = uget2(c);
		c += 2;
		outname[i].on_desc = uget2(c);
		c += 2;
		outname[i].on_valu = get4(c);
	}

	if (outhead.oh_nchar)
	{
		stringarea = malloc(outhead.oh_nchar);
		if (stringarea == NULL)
			fatal("out of memory.");
		if (fread(stringarea, outhead.oh_nchar, 1, f) != 1)
			return 0;
	}

	return 1;
}

/* Return the name of a symbol, or NULL. */

static char* symname(struct symbol* n)
{
	uint64_t off;

	if (!n->name_offset)
		return NULL;
	if (n->name_offset < ack_off_char)
		fatal("symbol name offset is outside the string table.");
	off = n->name_offset - ack_off_char;
	if (off >= outhead.oh_nchar)
		fatal("symbol name offset is outside the string table.");
	if (!memchr(stringarea + (size_t)off, 0, (size_t)(outhead.oh_nchar - off)))
		fatal("unterminated symbol name.");
	return stringarea + (size_t)off;
}

/* Collect the IAT slots defined by the platform's assembly.  Every
 * imported function appears as a symbol called __imp_<name>; its value is
 * the absolute address of its four-byte slot, which is only known after
 * led has added the section base. */

static void collect_imports(void)
{
	int i, j;

	if (outhead.oh_nname == 0)
		return;

	imports = malloc(sizeof(imports[0]) * (outhead.oh_nname + 1));
	if (imports == NULL)
		fatal("out of memory.");

	for (i = 0; i < outhead.oh_nname; i++)
	{
		struct symbol* n = &outname[i];
		char* name;
		int sectindex;

		name = symname(n);
		if (n->on_type & S_STB)
			continue;
		if (name == NULL || strncmp(name, IMPORT_PREFIX, IMPORT_PREFIX_LEN) != 0)
			continue;

		if (!name[IMPORT_PREFIX_LEN])
			fatal("empty import name.");
		sectindex = (n->on_type & S_TYP) - S_MIN;
		if (sectindex != ROM && sectindex != TEXT)
			fatal("%s: the import slot is not in .text or .rdata.", name);
		if (nimports && sectindex != iat_segment)
			fatal("import slots must all be in one segment.");
		iat_segment = sectindex;
		if (n->on_valu & 3)
			fatal("%s: the import slot is not word aligned.", name);

		imports[nimports].name = name + IMPORT_PREFIX_LEN;
		imports[nimports].slot = n->on_valu;
		nimports++;
	}

	/* A PE import address table is an array of equally sized slots.  Put
	 * them in address order and insist they are adjacent, so that one
	 * contiguous run of slots is one import address table. */

	for (i = 1; i < nimports; i++)
	{
		struct import tmp = imports[i];
		for (j = i; j > 0 && imports[j - 1].slot > tmp.slot; j--)
			imports[j] = imports[j - 1];
		imports[j] = tmp;
	}

	for (i = 1; i < nimports; i++)
		if ((uint64_t)imports[i].slot != (uint64_t)imports[i - 1].slot + IAT_ENTRY_SIZE)
			fatal("the import slots for %s and %s are not adjacent.",
			    imports[i - 1].name, imports[i].name);
}

/* Lay the image out: section sizes from the ack segment bases, then RVAs,
 * then file offsets. */

static uint32_t headersize;
static uint16_t section_count;

static void layout(void)
{
	uint64_t off, next;
	int i;

	outsection[S_TEXT].name = ".text";
	outsection[S_TEXT].characteristics
	    = ACK_IMAGE_SCN_CNT_CODE | ACK_IMAGE_SCN_MEM_EXECUTE | ACK_IMAGE_SCN_MEM_READ;
	outsection[S_TEXT].has_data = true;

	outsection[S_RDATA].name = ".rdata";
	/* Writable: the import address table is in here and the loader fills
	 * it in.  Windows faults binding imports into a read-only section. */
	outsection[S_RDATA].characteristics
	    = ACK_IMAGE_SCN_CNT_INITIALIZED_DATA | ACK_IMAGE_SCN_MEM_READ | ACK_IMAGE_SCN_MEM_WRITE;
	outsection[S_RDATA].has_data = true;

	outsection[S_DATA].name = ".data";
	outsection[S_DATA].characteristics
	    = ACK_IMAGE_SCN_CNT_INITIALIZED_DATA | ACK_IMAGE_SCN_MEM_READ | ACK_IMAGE_SCN_MEM_WRITE;
	outsection[S_DATA].has_data = true;

	outsection[S_BSS].name = ".bss";
	outsection[S_BSS].characteristics
	    = ACK_IMAGE_SCN_CNT_UNINITIALIZED_DATA | ACK_IMAGE_SCN_MEM_READ | ACK_IMAGE_SCN_MEM_WRITE;
	outsection[S_BSS].has_data = false;

	outsection[S_IDATA].name = ".idata";
	outsection[S_IDATA].characteristics = ACK_IMAGE_SCN_CNT_INITIALIZED_DATA | ACK_IMAGE_SCN_MEM_READ;
	outsection[S_IDATA].has_data = true;

	/* The ack segments must be where the PE loader can put them: inside
	 * the image and on a section boundary. */

	for (i = 0; i < NUM_SEGMENTS; i++)
	{
		if (outsect[i].os_base < IMAGE_BASE)
			fatal("segment %d at 0x%" PRIx32 " is below the image base 0x%" PRIx32 ".", i,
			    outsect[i].os_base, (uint32_t)IMAGE_BASE);
		if (rva_of(outsect[i].os_base) & (SECT_ALIGNMENT - 1))
			fatal("segment %d at 0x%" PRIx32 " is not on a 0x%" PRIx32
			      "-byte boundary relative to the image base.",
			    i, outsect[i].os_base, (uint32_t)SECT_ALIGNMENT);
	}

	/* The gap between one segment's base and the next segment's base is
	 * the size the segment occupies in the image. */

	if (outsect[TEXT].os_base < IMAGE_BASE + SECT_ALIGNMENT)
		fatal("the text segment overlaps the PE headers.");

	outsection[S_TEXT].vsize = outsect[ROM].os_base - outsect[TEXT].os_base;
	outsection[S_RDATA].vsize = outsect[DATA].os_base - outsect[ROM].os_base;
	outsection[S_DATA].vsize = outsect[BSS].os_base - outsect[DATA].os_base;
	outsection[S_BSS].vsize = align(outsect[BSS].os_size, SECT_ALIGNMENT);

	for (i = 0; i < NUM_SEGMENTS; i++)
	{
		if (outsect[i].os_flen > outsection[i].vsize)
			fatal("segment %d has more file data than its image extent.", i);
		outsection[i].rva = rva_of(outsect[i].os_base);
	}

	/* .idata goes after everything else. */

	next = (nimports + 1) * IAT_ENTRY_SIZE + (NUM_IMPORT_DLLS + 1) * IMPORT_DESCRIPTOR_SIZE;
	for (i = 0; i < nimports; i++)
		next += align(3 + (uint64_t)strlen(imports[i].name), 2);
	next += strlen(dllname) + 1;
	outsection[S_IDATA].vsize = align(next, 2);
	outsection[S_IDATA].rva
	    = align((uint64_t)outsection[S_BSS].rva + outsection[S_BSS].vsize, SECT_ALIGNMENT);

	/* The import tables live inside .idata; work out where. */

	{
		uint32_t base = outsection[S_IDATA].rva;
		uint64_t hint = (uint64_t)base + (NUM_IMPORT_DLLS + 1) * IMPORT_DESCRIPTOR_SIZE
		    + (nimports + 1) * IAT_ENTRY_SIZE;

		int_rva = pe32((uint64_t)base + (NUM_IMPORT_DLLS + 1) * IMPORT_DESCRIPTOR_SIZE);
		iat_rva = nimports ? rva_of(imports[0].slot) : 0;

		for (i = 0; i < nimports; i++)
		{
			/* Bit 31 identifies an ordinal import, not a hint/name RVA. */
			if (hint > INT32_MAX)
				fatal("import hint/name RVA exceeds the 31-bit PE32 limit.");
			imports[i].hintname_rva = pe32(hint);
			hint += align(3 + (uint64_t)strlen(imports[i].name), 2);
		}

		dllname_rva = pe32(hint);
	}

	/* A zero-width segment shares the next segment's RVA. Keep the ACK
	 * indices for layout and import patching, but omit empty PE sections.
	 * Do not insert a dummy page into an already linked image. */
	section_count = 0;
	for (i = 0; i < NUM_OUT_SECTIONS; i++)
		if (outsection[i].vsize)
			section_count++;

	headersize = align(DOS_HEADER_SIZE + 4 + FILE_HEADER_SIZE + OPTIONAL_HEADER_SIZE
	        + SECTION_HEADER_SIZE * section_count,
	    FILE_ALIGNMENT);

	/* File offsets. */

	off = headersize;
	for (i = 0; i < NUM_OUT_SECTIONS; i++)
	{
		outsection[i].rawoffset = pe32(off);
		outsection[i].rawsize
		    = outsection[i].has_data ? align(outsection[i].vsize, FILE_ALIGNMENT) : 0;
		off += outsection[i].rawsize;
	}
	(void)pe32(off);
	if (off > LONG_MAX)
		fatal("output extent exceeds the host file-position limit.");
}

/* Write out the MZ header and the DOS stub. */

static void emit_dos_header(void)
{
	static const unsigned char stub[] = {
		0x0E, 0x1F, 0xBA, 0x0E, 0x00, 0xB4, 0x09, 0xCD, 0x21, 0xB8, 0x01, 0x4C, 0xCD,
		0x21, 0x54, 0x68, 0x69, 0x73, 0x20, 0x70, 0x72, 0x6F, 0x67, 0x72, 0x61, 0x6D,
		0x20, 0x63, 0x61, 0x6E, 0x6E, 0x6F, 0x74, 0x20, 0x62, 0x65, 0x20, 0x72, 0x75,
		0x6E, 0x20, 0x69, 0x6E, 0x20, 0x44, 0x4F, 0x53, 0x20, 0x6D, 0x6F, 0x64, 0x65,
		0x2E, 0x0D, 0x0D, 0x0A, 0x24,
	};
	int i;

	emit16(0x5A4D); /* e_magic = MZ */
	emit16(0x0090); /* e_cblp */
	emit16(0x0003); /* e_cp */
	emit16(0x0000); /* e_crlc */
	emit16(0x0004); /* e_cparhdr */
	emit16(0x0000); /* e_minalloc */
	emit16(0xFFFF); /* e_maxalloc */
	emit16(0x0000); /* e_ss */
	emit16(0x00B8); /* e_sp */
	emit16(0x0000); /* e_csum */
	emit16(0x0000); /* e_ip */
	emit16(0x0000); /* e_cs */
	emit16(0x0040); /* e_lfarlc */
	emit16(0x0000); /* e_ovno */
	for (i = 0; i < 4; i++)
		emit16(0x0000); /* e_res */
	emit16(0x0000); /* e_oemid */
	emit16(0x0000); /* e_oeminfo */
	for (i = 0; i < 10; i++)
		emit16(0x0000); /* e_res2 */
	emit32(PE_OFFSET); /* e_lfanew */

	writef(stub, sizeof(stub), 1);
	emitpad(PE_OFFSET - 0x40 - (uint32_t)sizeof(stub));
}

/* Until binding, the import address table and the lookup table must
 * contain the same hint/name RVAs and a final null entry. */
static void emit_thunks(void)
{
	int i;
	for (i = 0; i < nimports; i++)
		emit32(imports[i].hintname_rva);
	emit32(0);
}

/* Patch only the space reserved by the runtime. Older libsys archives
 * can put another object's ROM data immediately after the last slot. */
static void validate_iat(void)
{
	struct outsect* segment = &outsect[iat_segment];
	struct outsection* section = &outsection[iat_segment];
	uint32_t offset = imports[0].slot - segment->os_base;
	uint64_t terminator = (uint64_t)offset + nimports * IAT_ENTRY_SIZE;
	if (imports[0].slot < segment->os_base || terminator + IAT_ENTRY_SIZE > segment->os_size
	    || terminator + IAT_ENTRY_SIZE > section->rawsize)
		fatal("no space for the import address table and its terminator.");

	/* Uninitialized trailing bytes are already zero-filled by the writer. */
	if (terminator < segment->os_flen)
	{
		unsigned char word[IAT_ENTRY_SIZE] = { 0 };
		size_t count = segment->os_flen - terminator;
		if (count > sizeof(word))
			count = sizeof(word);
		seek_file(input, (uint64_t)segment->os_foff + terminator, "input");
		if (fread(word, 1, count, input) != count)
			fatal("cannot read import address table terminator.");
		if (get4(word) != 0)
			fatal("missing import address table terminator; rebuild win32 libsys.");
	}
}

static void emit_iat(void)
{
	uint32_t offset = imports[0].slot - outsect[iat_segment].os_base;
	seek_file(output, (uint64_t)outsection[iat_segment].rawoffset + offset,
	    "import address table");
	emit_thunks();
}

/* Write the import directory: one descriptor, its name table, the
 * hint/name entries and the DLL name. */

static void emit_idata(void)
{
	uint32_t ndesc = NUM_IMPORT_DLLS + 1;
	int i;

	for (i = 0; i < (int)NUM_IMPORT_DLLS; i++)
	{
		emit32(int_rva); /* OriginalFirstThunk */
		emit32(0); /* TimeDateStamp */
		emit32(0); /* ForwarderChain */
		emit32(dllname_rva); /* Name */
		emit32(iat_rva); /* FirstThunk */
	}
	emitpad(IMPORT_DESCRIPTOR_SIZE); /* terminator */

	emit_thunks();

	for (i = 0; i < nimports; i++)
	{
		uint32_t size = pe32(3 + (uint64_t)strlen(imports[i].name));
		uint32_t pad = align(size, 2) - size;

		emit16(0); /* hint */
		emitstr(imports[i].name);
		emit8(0);
		emitpad(pad);
	}

	emitstr(dllname);
	emit8(0);
	/* Pad to the raw size in the section header, not the virtual size: the
	 * Windows loader rejects an image whose last section runs past the end
	 * of the file ("not a valid Win32 application"); wine does not check. */
	{
		uint32_t position = output_position();
		uint64_t end = (uint64_t)outsection[S_IDATA].rawoffset + outsection[S_IDATA].rawsize;
		if (position > end)
			fatal("internal error: import data exceeds its file extent.");
		emitpad((uint32_t)(end - position));
	}

	(void)ndesc;
}

/* Refuse source aliases and non-files before opening a named destination.
 * Windows' CRT stat inode is not an identity; use the native file index. */

static void validate_destination(const char* path)
{
	struct stat destination;
	if (stat(path, &destination) != 0)
		return;
	if (!S_ISREG(destination.st_mode))
		fatal("output must be a regular file.");
#ifdef _WIN32
	{
		BY_HANDLE_FILE_INFORMATION source_info, destination_info;
		HANDLE source_handle = (HANDLE)_get_osfhandle(_fileno(input));
		HANDLE destination_handle = CreateFileA(path, 0,
		    FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, NULL,
		    OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
		int source_ok = GetFileInformationByHandle(source_handle, &source_info);
		int destination_ok;
		if (destination_handle == INVALID_HANDLE_VALUE)
			fatal("cannot inspect output file.");
		destination_ok = GetFileInformationByHandle(destination_handle, &destination_info);
		CloseHandle(destination_handle);
		if (!source_ok || !destination_ok)
			fatal("cannot compare input and output files.");
		if (source_info.dwVolumeSerialNumber == destination_info.dwVolumeSerialNumber
		    && source_info.nFileIndexHigh == destination_info.nFileIndexHigh
		    && source_info.nFileIndexLow == destination_info.nFileIndexLow)
			fatal("input and output refer to the same file.");
	}
#else
	{
		struct stat source;
		if (fstat(fileno(input), &source) != 0)
			fatal("cannot inspect input file.");
		if (source.st_dev == destination.st_dev && source.st_ino == destination.st_ino)
			fatal("input and output refer to the same file.");
	}
#endif
}

/* Hosted standard streams can accept seeks without repositioning their
 * underlying descriptor. Private temporary files give both input re-reads
 * and output patching real seekable storage, including when using pipes. */

static void spool_stdin(void)
{
	unsigned char buffer[BUFSIZ];
	size_t count;
	FILE* temporary = tmpfile();
	if (!temporary)
		fatal("unable to create a temporary input file.");
	while ((count = fread(buffer, 1, sizeof(buffer), stdin)) != 0)
		if (fwrite(buffer, 1, count, temporary) != count)
			fatal("temporary input write error.");
	if (ferror(stdin))
		fatal("input read error.");
	if (fflush(temporary) != 0)
		fatal("temporary input write error.");
	input = temporary;
	seek_file(input, 0, "input");
}

static void copy_to_stdout(void)
{
	unsigned char buffer[BUFSIZ];
	size_t count;
	seek_file(output, 0, "temporary image");
	while ((count = fread(buffer, 1, sizeof(buffer), output)) != 0)
		if (fwrite(buffer, 1, count, stdout) != count)
			fatal("output write error");
	if (ferror(output))
		fatal("temporary image read error.");
	if (fflush(stdout) != 0)
		fatal("output write error");
}

int main(int argc, char* argv[])
{
	uint32_t sizeofimage, sizeofcode, sizeofdata, sizeofbss;
	const char* destination = NULL;
	int i;

	input = stdin;
	output = stdout;
	program = argv[0];

	while ((argc > 1) && (argv[1][0] == '-'))
	{
		switch (argv[1][1])
		{
			case 'h':
				fprintf(stderr, "Syntax: %s [-h] [-v] <inputfile> <outputfile>\n", program);
				exit(0);

			case 'v':
				verbose = true;
				break;

			default:
			syntaxerror:
				fatal("syntax error --- try -h for help");
		}

		argv++;
		argc--;
	}

	switch (argc)
	{
		case 1: /* No parameters --- read from stdin, write to stdout. */
			break;

		case 3: /* Both input and output files specified. */
			destination = argv[2];
			/* fall through */

		case 2: /* Input file specified. */
			input = fopen(argv[1], "rb");
			if (!input)
				fatal("unable to open input file.");
			break;

		default:
			goto syntaxerror;
	}

#ifdef _WIN32
	if (input == stdin && _setmode(_fileno(stdin), _O_BINARY) < 0)
		fatal("cannot set binary input mode.");
	if (!destination && _setmode(_fileno(stdout), _O_BINARY) < 0)
		fatal("cannot set binary output mode.");
#endif

	if (input == stdin)
		spool_stdin();
	if (!rhead(input, &outhead))
		fatal("failed to read file header.");
	if (BADMAGIC(outhead))
		fatal("this isn't an ack object file.");
	if (HAS_WIDE_MARKER(outhead))
		fatal("wide object not supported\n");
	if (outhead.oh_nrelo > 0)
		fatal("the input file still has relocation information.");
	if (!((outhead.oh_nsect == NUM_SEGMENTS) || (outhead.oh_nsect == (NUM_SEGMENTS + 1))))
		fatal("the input file must have %d sections, not %ld.", NUM_SEGMENTS,
		    (long)outhead.oh_nsect);

	for (i = 0; i < outhead.oh_nsect; i++)
	{
		if (!rsect(input, &outsect[i]))
			fatal("failed to read section header %d.", i);
	}

	validate_input();

	if (!rnames(input))
		fatal("failed to read symbol table.");

	if (outsect[BSS].os_flen != 0)
		fatal("the bss space contains initialized data.");

	if (!follows(&outsect[BSS], &outsect[DATA]))
		fatal("the bss segment must follow the data segment.");

	if (!follows(&outsect[ROM], &outsect[TEXT]))
		fatal("the rom segment must follow the text segment.");

	if (!follows(&outsect[DATA], &outsect[ROM]))
		fatal("the data segment must follow the rom segment.");

	if (outhead.oh_nsect == (NUM_SEGMENTS + 1))
	{
		if (!follows(&outsect[NUM_SEGMENTS], &outsect[BSS]))
			fatal("end segment must follow bss");
		if (outsect[NUM_SEGMENTS].os_size != 0)
			fatal("end segment must be empty");
	}

	collect_imports();
	layout();

	sizeofcode = outsection[S_TEXT].rawsize;
	sizeofdata = pe32((uint64_t)outsection[S_RDATA].rawsize + outsection[S_DATA].rawsize
	    + outsection[S_IDATA].rawsize);
	sizeofbss = outsection[S_BSS].vsize;
	sizeofimage = align((uint64_t)outsection[S_IDATA].rva + outsection[S_IDATA].vsize, SECT_ALIGNMENT);
	if ((uint64_t)IMAGE_BASE + sizeofimage > (UINT64_C(1) << 32))
		fatal("the image exceeds the PE32 address space.");
	if (nimports)
		validate_iat();

	if (nimports == 0)
		fprintf(stderr, "Warning: no %s symbols: the image imports nothing.\n",
		    IMPORT_PREFIX);

	/* All input, import and layout checks precede destination replacement. */
	if (destination)
	{
		validate_destination(destination);
		output = fopen(destination, "wb");
		if (!output)
			fatal("unable to open output file.");
		outputfile = (char*)destination;
	}
	else
	{
		output = tmpfile();
		if (!output)
			fatal("unable to create a temporary image file.");
	}

	emit_dos_header();

	/* PE signature. */

	writef("PE\0\0", 4, 1);

	/* Image file header. */

	emit16(ACK_IMAGE_FILE_MACHINE_I386);
	emit16(section_count);
	emit32(0); /* TimeDateStamp: reproducible output */
	emit32(0); /* PointerToSymbolTable */
	emit32(0); /* NumberOfSymbols */
	emit16(OPTIONAL_HEADER_SIZE);
	emit16(ACK_IMAGE_FILE_RELOCS_STRIPPED | ACK_IMAGE_FILE_EXECUTABLE_IMAGE
	    | ACK_IMAGE_FILE_LINE_NUMS_STRIPPED | ACK_IMAGE_FILE_LOCAL_SYMS_STRIPPED
	    | ACK_IMAGE_FILE_32BIT_MACHINE);

	/* Optional header. */

	emit16(0x010B); /* magic: PE32 */
	emit8(0); /* MajorLinkerVersion */
	emit8(0); /* MinorLinkerVersion */
	emit32(sizeofcode);
	emit32(sizeofdata);
	emit32(sizeofbss);
	emit32(rva_of(outsect[TEXT].os_base)); /* AddressOfEntryPoint */
	emit32(outsection[S_TEXT].rva); /* BaseOfCode */
	emit32(outsection[S_RDATA].rva); /* BaseOfData */
	emit32(IMAGE_BASE);
	emit32(SECT_ALIGNMENT);
	emit32(FILE_ALIGNMENT);
	emit16(4); /* MajorOperatingSystemVersion */
	emit16(0); /* MinorOperatingSystemVersion */
	emit16(0); /* MajorImageVersion */
	emit16(0); /* MinorImageVersion */
	emit16(4); /* MajorSubsystemVersion */
	emit16(0); /* MinorSubsystemVersion */
	emit32(0); /* Win32VersionValue */
	emit32(sizeofimage);
	emit32(headersize);
	emit32(0); /* CheckSum */
	emit16(ACK_IMAGE_SUBSYSTEM_WINDOWS_CUI);
	emit16(0); /* DllCharacteristics */
	/* Commit the whole stack up front.  ACK code does not probe the stack,
	 * so a frame larger than a page would step over Windows' guard page and
	 * fault; wine commits the stack anyway and never shows this. */
	emit32(0x00100000); /* SizeOfStackReserve */
	emit32(0x00100000); /* SizeOfStackCommit */
	emit32(0x00100000); /* SizeOfHeapReserve */
	emit32(0x00001000); /* SizeOfHeapCommit */
	emit32(0); /* LoaderFlags */
	emit32(NUM_DATA_DIRS);

	/* Data directories: the import directory (entry 1) and the import
	 * address table (entry 12).  The IAT lives in .rdata; naming it lets the
	 * Windows loader make it writable while it binds the imports. */

	emit32(0); /* ExportTable */
	emit32(0);
	emit32(outsection[S_IDATA].rva); /* ImportTable */
	emit32((NUM_IMPORT_DLLS + 1) * IMPORT_DESCRIPTOR_SIZE);
	for (i = 2; i < (int)NUM_DATA_DIRS; i++)
	{
		if (i == 12 && nimports)
		{
			emit32(iat_rva); /* IAT */
			emit32((nimports + 1) * IAT_ENTRY_SIZE);
			continue;
		}
		emit32(0);
		emit32(0);
	}

	/* Section headers. */

	for (i = 0; i < NUM_OUT_SECTIONS; i++)
	{
		char name[8] = { 0 };
		size_t length;

		if (!outsection[i].vsize)
			continue;

		length = strlen(outsection[i].name);
		if (length > sizeof(name))
			fatal("internal error: section name too long");
		memcpy(name, outsection[i].name, length);

		writef(name, 1, sizeof(name));
		emit32(outsection[i].vsize);
		emit32(outsection[i].rva);
		emit32(outsection[i].has_data ? outsection[i].rawsize : 0);
		emit32(outsection[i].has_data ? outsection[i].rawoffset : 0);
		emit32(0); /* PointerToRelocations */
		emit32(0); /* PointerToLinenumbers */
		emit16(0); /* NumberOfRelocations */
		emit16(0); /* NumberOfLinenumbers */
		emit32(outsection[i].characteristics);
	}

	{
		uint32_t position = output_position();
		if (position > headersize)
			fatal("internal error: the headers overlap the first section.");
		emitpad(headersize - position);
	}

	/* Write out the ack segments, padded to whole file blocks. */

	seek_file(output, outsection[S_TEXT].rawoffset, "output");
	emits(&outsect[TEXT]);
	emitpad(outsection[S_TEXT].vsize - outsect[TEXT].os_flen);

	seek_file(output, outsection[S_RDATA].rawoffset, "output");
	emits(&outsect[ROM]);
	emitpad(outsection[S_RDATA].vsize - outsect[ROM].os_flen);

	seek_file(output, outsection[S_DATA].rawoffset, "output");
	emits(&outsect[DATA]);
	emitpad(outsection[S_DATA].vsize - outsect[DATA].os_flen);

	if (nimports)
		emit_iat();

	/* .bss has no file image, so .idata starts where it would be. */

	seek_file(output, outsection[S_IDATA].rawoffset, "output");
	emit_idata();

	if (ferror(output))
		fatal("output write error");
	if (fflush(output) != 0)
		fatal("output write error");
	if (!destination)
		copy_to_stdout();
	if (fclose(output) != 0)
		fatal("output write error");

	if (verbose)
	{
		printf("        rva      size     file     name\n");
		for (i = 0; i < NUM_OUT_SECTIONS; i++)
		{
			if (!outsection[i].vsize)
				continue;
			printf("  %08" PRIx32 " %08" PRIx32 " %08" PRIx32 " %s\n", outsection[i].rva,
			    outsection[i].vsize, outsection[i].rawsize, outsection[i].name);
		}
		printf("image  : %08" PRIx32 " headers %08" PRIx32 " entry %08" PRIx32 "\n", sizeofimage,
		    headersize, rva_of(outsect[TEXT].os_base));
		printf("imports: %d from %s\n", nimports, dllname);
		for (i = 0; i < nimports; i++)
			printf("  %08" PRIx32 " %s\n", imports[i].slot, imports[i].name);
	}

	return 0;
}
