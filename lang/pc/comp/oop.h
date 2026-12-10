/* Turbo Pascal objects and Delphi/FPC classes (oop.c).
 *
 * An object type is a record type with an objinfo; a class type is a
 * pointer to such a record (instances live on the heap).  Methods are
 * ordinary routines named "type.method" with a hidden first parameter
 * self (a var parameter of the record type for objects, a value parameter
 * of the class type for classes); the record's scope holds a D_METHOD
 * entry per method that points at the routine.  Virtual methods are
 * called through a table (VMT) whose address an object holds at
 * oi_vmtoff:
 *	vmt[0]	the parent's VMT or 0
 *	vmt[1]	the type's name as a length-prefixed string
 *	vmt[2]	the instance size
 *	vmt[3..]	the virtual methods
 */
#ifndef OOP_H_
#define OOP_H_

#define OBJ_OBJECT	1	/* Turbo Pascal object */
#define OBJ_CLASS	2	/* Delphi/FPC class */

#define M_VIRTUAL	0x01	/* virtual or dynamic */
#define M_CTOR		0x02	/* constructor */
#define M_DTOR		0x04	/* destructor */
#define M_ABSTRACT	0x08
#define M_OVERRIDE	0x10
#define M_CLASSM	0x20	/* class method: no self */

#define OOP_VIRTUAL	1	/* call through the VMT (nd_slot) */
#define OOP_NEW		2	/* TClass.Create: allocate, then construct */
#define OOP_SETVMT	3	/* object constructor: store the VMT first */

#define VMT_HDR		3	/* words before the first method in a VMT */

struct objinfo {
	int oi_kind;			/* OBJ_* */
	struct idf *oi_name;		/* the type's name */
	struct type *oi_parent;		/* the parent's record type, or 0 */
	struct type *oi_rec;		/* the record type */
	struct type *oi_self;		/* the type of self: oi_rec or the
					 * class (pointer) type */
	struct scope *oi_scope;		/* members */
	arith oi_size;			/* bytes allocated so far */
	int oi_align;
	arith oi_vmtoff;		/* offset of the VMT pointer, -1: none */
	int oi_nslots, oi_maxslots;
	struct def **oi_slots;		/* the virtual methods, by slot */
	int oi_virtual;			/* a virtual method was declared */
	char *oi_vmtname;		/* the VMT's (file-local) name */
	int oi_forward;			/* "TFoo = class;" without members yet */
};

struct node;
struct def;
struct idf;
struct type;
struct paramlist;
struct scopelist;
struct objinfo;

extern struct type *SelfParamType;	/* EnterParamList: enter self first */
extern int SelfParamVar;		/* ... as a var parameter */
extern struct idf *TypeDefIdf;		/* the type being defined */
extern struct idf *OopDefined;		/* defined early by ObjectType */
extern int OopImporting;		/* interface of an imported unit */
extern int oop_types_seen;

int oop_is_type_start(void);
int oop_is_member_kw(const char *kw);
int oop_is_directive(const char *s);
int oop_propkw_arg(const char *s);
int oop_impl_kw(void);
int oop_directive(const char *s);
struct objinfo *oop_begin(struct idf *kw);
void oop_parent(struct objinfo *oi, struct idf *id);
void oop_fields(struct objinfo *oi, struct node *idlist, struct type *tp);
void oop_method_open(struct objinfo *oi, int mflags);
struct type *oop_method_type(struct objinfo *oi, int mflags, struct node *fpl,
		struct type *rtp);
void oop_add_method(struct objinfo *oi, struct node *nd, struct type *tp,
		struct scopelist *scl, int mflags);
void oop_property(struct objinfo *oi, struct idf *name, struct type *tp,
		struct idf *rd, struct idf *wr);
struct type *oop_end(struct objinfo *oi, int hasbody);
void oop_parent_done(struct objinfo *oi);
struct type *oop_classref_type(void);

int oop_impl_name(struct node **pnd, struct idf *mname);
void oop_body_begin(struct def *df);
void oop_body_end(struct def *df);

int oop_call(struct node *expp, int inherited);
int oop_method_value(struct node *expp);
int oop_is_method_ref(struct node *nd);
struct node *oop_inherited(struct node *name, struct node *args);
int oop_property_read(struct node *expp);
int oop_is_property_name(struct idf *id);
int oop_is_method_name(struct idf *id);
int oop_skip_lookup(struct node *nd);
int oop_property_assign(struct node *left, struct node *right);
int oop_derived(struct type *actual, struct type *formal);
struct objinfo *oop_info(struct type *tp);
void oop_code_call_pre(struct node *nd);
int oop_code_call(struct node *nd, arith nbpar);
#endif
