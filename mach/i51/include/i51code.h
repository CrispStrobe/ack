/* Constants in code memory, variables in internal RAM on the i51
 * platforms (I51-PLAN M3.7, M3.12).
 *
 * ACK C has no code-space qualifier, so a table meant to stay in flash
 * is declared with CODE_TABLE and read with CODE_READ8 / CODE_READ16:
 *
 *	static CODE_TABLE(unsigned char, sine)[64] = { ... };
 *	x = CODE_READ8(sine, i);
 *
 * mach/i51/be places any data named NAME__code in code memory: it uses
 * no xdata and is not copied at reset. Its address is a code address, so
 * do not index the table directly (name__code[i] would read xdata at
 * that address); go through these macros or code_memcpy. */
#ifndef _I51CODE_H
#define _I51CODE_H

#define CODE_TABLE(type, name) const type name##__code
#define CODE_ADDR(name, i) ((const void*)&(name##__code)[i])
#define CODE_READ8(name, i) code_read8(CODE_ADDR(name, i))
#define CODE_READ16(name, i) code_read16(CODE_ADDR(name, i))

/* Variables in internal RAM (mach/i51/README, section 2). mach/i51/be
 * keeps file statics whose address is never taken in idata by itself,
 * up to 24 bytes per file. IDATA(name) names a variable that lives there
 * in every file, exported or not:
 *
 *	int IDATA(ticks);		(extern int IDATA(ticks); elsewhere)
 *	IDATA(ticks)++;
 *
 * Its address cannot be taken (the compiler stops with an error): idata
 * is not part of EM's address space. */
#define IDATA(name) name##__idata

/* Read a byte / a little-endian word at a code address. */
unsigned char code_read8(const void* code_address);
unsigned int code_read16(const void* code_address);

/* Copy n bytes from code memory to data memory; returns dst. */
void* code_memcpy(void* dst, const void* code_address, unsigned int n);

#endif
