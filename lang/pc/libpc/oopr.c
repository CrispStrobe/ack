/* Run-time support for Turbo Pascal objects and Delphi/FPC classes
 * (lang/pc/comp/oop.c).  A VMT is
 *	vmt[0] parent VMT or 0, vmt[1] name (length-prefixed),
 *	vmt[2] instance size, vmt[3...] virtual methods;
 * a class instance holds its VMT's address in its first word.
 */
#include <stdlib.h>
#include <em_abs.h>
#include "pc.h"

typedef void (*_oop_proc)(void*);

/* TClass.Create: a zeroed instance of size bytes with the given VMT */
void* _cnew(int size, void** vmt)
{
	void** p = (void**)calloc(1, (size_t)(size > 0 ? size : 1));

	if (!p)
		_trp(EHEAP);
	p[0] = (void*)vmt;
	return (void*)p;
}

void _tobj_create(void* self)
{
	(void)self;
}

void _tobj_destroy(void* self)
{
	(void)self;
}

/* obj.Free: call the (virtual) destructor Destroy and release the
 * instance; nothing for nil. */
void _tobj_free(void* self)
{
	void** vmt;

	if (!self)
		return;
	vmt = *(void***)self;
	((_oop_proc)vmt[3])(self);
	free(self);
}

/* obj.ClassName: the name as a string (length byte, then characters) */
char* _tobj_classname(void* self)
{
	static char none[1];

	if (!self)
		return none;
	return (char*)(*(void***)self)[1];
}

/* a call of an abstract method */
void _pc_abstract(void)
{
	_trp(EILLINS);
}
