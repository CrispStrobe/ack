/* Turbo Pascal objects and Delphi/FPC classes: see oop.h. */

#include    "parameters.h"
#include	"debug.h"

#include    <stdlib.h>
#include    <stdio.h>
#include    <string.h>
#include	<alloc.h>
#include	<assert.h>
#include	<em.h>
#include	<em_arith.h>
#include	<em_label.h>

#include	"LLlex.h"
#include	"Lpars.h"
#include	"def.h"
#include	"desig.h"
#include	"enter.h"
#include	"idf.h"
#include	"main.h"
#include	"misc.h"
#include	"node.h"
#include	"scope.h"
#include	"type.h"
#include	"error.h"
#include	"lookup.h"
#include	"code.h"
#include	"oop.h"

struct type *SelfParamType;
int SelfParamVar;
struct idf *TypeDefIdf;
struct idf *OopDefined;
int OopImporting;

/* The method whose body is being compiled, innermost first. */
struct mctx {
	struct def *mc_df;		/* the routine */
	struct scopelist *mc_scl;	/* its scope list ... */
	struct scopelist *mc_members;	/* ... and the members' one after it */
	struct withdesig *mc_wds;
};
#define MAXMCTX 16
static struct mctx mctx[MAXMCTX];
static int nmctx;

static void add_method_name(struct idf *id);

static struct def *find_visible(struct idf *id)
{
	struct scopelist *scl;
	struct def *df;

	for (scl = CurrVis; scl; scl = nextvisible(scl))
		if ((df = lookup(id, scl->sc_scope, D_INUSE)))
			return df;
	return 0;
}

struct objinfo *oop_info(struct type *tp)
{
	return tp ? tp->tp_obj : 0;
}

int oop_is_type_start(void)
{
	char *s;

	if (options['s'] || dot.tk_symb != IDENT)
		return 0;
	s = dot.TOK_IDF->id_text;
	if (strcmp(s, "object") && strcmp(s, "class"))
		return 0;
	/* ISO Pascal: a type (or anything) may be called object */
	return !find_visible(dot.TOK_IDF);
}

int oop_types_seen;	/* an object/class type was declared: the lexer
			 * reserves constructor and destructor */

/* 1: visibility, 2: constructor, 3: destructor, 4: property, 5: class */
int oop_is_member_kw(const char *s)
{
	if (!strcmp(s, "private") || !strcmp(s, "public")
	    || !strcmp(s, "protected") || !strcmp(s, "published")
	    || !strcmp(s, "strict") || !strcmp(s, "automated"))
		return 1;
	if (!strcmp(s, "constructor")) return 2;
	if (!strcmp(s, "destructor")) return 3;
	if (!strcmp(s, "property")) return 4;
	if (!strcmp(s, "class")) return 5;
	return 0;
}

int oop_is_directive(const char *s)
{
	static const char *dirs[] = {
		"virtual", "dynamic", "override", "abstract", "overload",
		"reintroduce", "static", "inline", "cdecl", "stdcall",
		"register", "pascal", "message", "final", "export",
		"assembler", "deprecated", "platform", "experimental",
		"safecall", "noinline", 0
	};
	int i;

	for (i = 0; dirs[i]; i++)
		if (!strcmp(s, dirs[i]))
			return 1;
	return 0;
}

/* At a routine in a declaration part: 1 constructor/destructor,
 * 2 "class" (procedure/function follows), 0 otherwise. */
int oop_impl_kw(void)
{
	char *s;

	if (options['s'] || dot.tk_symb != IDENT)
		return 0;
	s = dot.TOK_IDF->id_text;
	if (!strcmp(s, "constructor") || !strcmp(s, "destructor"))
		return 1;
	if (!strcmp(s, "class"))
		return 2;
	return 0;
}

int oop_propkw_arg(const char *s)
{
	return !strcmp(s, "read") || !strcmp(s, "write") || !strcmp(s, "default")
		|| !strcmp(s, "stored") || !strcmp(s, "index")
		|| !strcmp(s, "implements");
}

int oop_directive(const char *s)
{
	if (!strcmp(s, "virtual") || !strcmp(s, "dynamic"))
		return M_VIRTUAL;
	if (!strcmp(s, "override"))
		return M_OVERRIDE;
	if (!strcmp(s, "abstract"))
		return M_ABSTRACT;
	return 0;
}

static void add_slot(struct objinfo *oi, int slot, struct def *df)
{
	if (slot >= oi->oi_maxslots)
	{
		int n = oi->oi_maxslots ? 2 * oi->oi_maxslots : 8;
		while (n <= slot)
			n *= 2;
		oi->oi_slots = (struct def **) realloc(oi->oi_slots,
				n * sizeof(struct def *));
		if (!oi->oi_slots)
			fatal("out of memory");
		memset(oi->oi_slots + oi->oi_maxslots, 0,
			(n - oi->oi_maxslots) * sizeof(struct def *));
		oi->oi_maxslots = n;
	}
	oi->oi_slots[slot] = df;
	if (slot >= oi->oi_nslots)
		oi->oi_nslots = slot + 1;
	df->prc_slot = slot;
}

/* A one-parameter (self: pointer) routine of TObject, implemented in libpc. */
static struct def *root_routine(char *name, int mflags, struct type *res)
{
	struct def *df = new_def();
	struct def *self = new_def();
	struct paramlist *pr = new_paramlist();

	self->df_kind = D_VARIABLE;
	self->df_type = gen_pointer_type;
	self->df_flags = D_VALPAR | D_SET | D_USED;
	self->df_idf = str2idf("self", 0);
	self->df_scope = PervasiveScope;
	pr->par_def = self;
	pr->par_sec_start = 1;

	df->df_kind = res ? D_FUNCTION : D_PROCEDURE;
	df->df_type = res ? func_type(pr, pointer_size, res)
			: proc_type(pr, pointer_size);
	df->df_scope = PervasiveScope;
	df->df_flags = D_SET | D_USED;
	df->df_idf = str2idf(name, 1);
	df->prc_name = name;
	df->prc_mflags = mflags;
	df->prc_slot = -1;
	return df;
}

static void add_entry(struct objinfo *oi, char *name, struct def *rdf)
{
	struct def *e = define(str2idf(name, 1), oi->oi_scope, D_METHOD);

	if (e)
	{
		e->usd_def = rdf;
		e->df_type = rdf->df_type;
	}
}

/* A class with no (known) parent derives from TObject: its VMT pointer
 * is the first word, and it has Create, Destroy (virtual), Free and
 * ClassName.
 */
static void oop_root(struct objinfo *oi)
{
	static struct def *r_create, *r_destroy, *r_free, *r_classname;

	if (!r_create)
	{
		r_create = root_routine("_tobj_create", M_CTOR, 0);
		r_destroy = root_routine("_tobj_destroy", M_DTOR | M_VIRTUAL, 0);
		r_free = root_routine("_tobj_free", 0, 0);
		r_classname = root_routine("_tobj_classname", 0,
				turbo_string255_type);
	}
	oi->oi_vmtoff = 0;
	oi->oi_size = pointer_size;
	add_entry(oi, "create", r_create);
	add_entry(oi, "destroy", r_destroy);
	add_entry(oi, "free", r_free);
	add_entry(oi, "classname", r_classname);
	oi->oi_nslots = 0;
	add_slot(oi, 0, r_destroy);
	r_destroy->prc_slot = 0;
}

struct objinfo *oop_begin(struct idf *kw)
{
	struct objinfo *oi;
	struct def *df;
	struct type *rec;

	df = TypeDefIdf ? lookup(TypeDefIdf, CurrentScope, D_INUSE) : 0;
	if (df && df->df_kind == D_TYPE && df->df_type->tp_obj
	    && df->df_type->tp_obj->oi_forward)
	{
		/* TFoo = class; ... TFoo = class(...) ... end */
		oi = df->df_type->tp_obj;
		oi->oi_forward = 0;
		OopDefined = TypeDefIdf;
		TypeDefIdf = 0;
		return oi;
	}

	oi = (struct objinfo *) calloc(1, sizeof(struct objinfo));
	if (!oi)
		fatal("out of memory");
	oop_types_seen = 1;
	oi->oi_kind = strcmp(kw->id_text, "class") ? OBJ_OBJECT : OBJ_CLASS;
	oi->oi_name = TypeDefIdf;
	TypeDefIdf = 0;
	oi->oi_vmtoff = -1;
	oi->oi_align = struct_align;

	open_scope();
	oi->oi_scope = CurrentScope;
	close_scope(0);

	rec = standard_type(T_RECORD, struct_align, (arith) 0);
	rec->rec_scope = oi->oi_scope;
	rec->tp_obj = oi;
	oi->oi_rec = rec;
	if (oi->oi_kind == OBJ_CLASS)
	{
		oi->oi_self = construct_type(T_POINTER, rec);
		oi->oi_self->tp_obj = oi;
	}
	else
		oi->oi_self = rec;

	/* Define the name now: members refer to their own type. */
	if (oi->oi_name && (df = define(oi->oi_name, CurrentScope, D_TYPE)))
	{
		df->df_type = oi->oi_self;
		df->df_flags |= D_SET;
		OopDefined = oi->oi_name;
	}
	return oi;
}

static int have_parent;

void oop_parent(struct objinfo *oi, struct idf *id)
{
	struct def *pd, *d;
	struct objinfo *pi;

	if (have_parent++)
		return;		/* implemented interfaces */
	pd = find_visible(id);
	pi = (pd && (pd->df_kind & (D_TYPE | D_FTYPE))) ? oop_info(pd->df_type) : 0;
	if (!pi || pi->oi_forward || pi->oi_kind != oi->oi_kind)
	{
		if (oi->oi_kind == OBJ_CLASS)
		{
			/* TObject, TInterfacedObject, a library class: the
			 * root's members are what we know of them. */
			oop_root(oi);
			return;
		}
		error("\"%s\" is not an object type", id->id_text);
		return;
	}
	oi->oi_parent = pi->oi_rec;
	oi->oi_size = pi->oi_size;
	oi->oi_align = pi->oi_align;
	oi->oi_vmtoff = pi->oi_vmtoff;
	oi->oi_virtual = pi->oi_virtual;
	for (d = pi->oi_scope->sc_def; d; d = d->df_nextinscope)
	{
		struct def *nd;
		if (!(d->df_kind & (D_FIELD | D_METHOD | D_PROPERTY)))
			continue;
		if ((nd = define(d->df_idf, oi->oi_scope, d->df_kind)))
		{
			nd->df_type = d->df_type;
			nd->df_flags = d->df_flags;
			nd->df_value = d->df_value;
		}
	}
	/* properties name the parent's fields and methods: point them at
	 * the copies, which are the ones a with-designator can find */
	for (d = oi->oi_scope->sc_def; d; d = d->df_nextinscope)
	{
		if (d->df_kind != D_PROPERTY)
			continue;
		if (d->prop_read)
			d->prop_read = lookup(d->prop_read->df_idf, oi->oi_scope, D_INUSE);
		if (d->prop_write)
			d->prop_write = lookup(d->prop_write->df_idf, oi->oi_scope, D_INUSE);
	}
	if (pi->oi_nslots)
	{
		int i;
		for (i = 0; i < pi->oi_nslots; i++)
		{
			struct def *sd = pi->oi_slots[i];
			int keep = sd->prc_slot;
			add_slot(oi, i, sd);
			sd->prc_slot = keep;
		}
	}
}

void oop_parent_done(struct objinfo *oi)
{
	if (!have_parent && oi->oi_kind == OBJ_CLASS && !oi->oi_parent
	    && oi->oi_vmtoff < 0)
		oop_root(oi);
	have_parent = 0;
}

void oop_fields(struct objinfo *oi, struct node *idlist, struct type *tp)
{
	EnterFieldList(idlist, tp, oi->oi_scope, &oi->oi_size, 0);
}

struct type *oop_method_type(struct objinfo *oi, int mflags, struct node *fpl,
		struct type *rtp)
{
	struct paramlist *pr = 0;
	arith nb;

	if (!(mflags & M_CLASSM))
	{
		SelfParamType = oi->oi_self;
		SelfParamVar = oi->oi_kind == OBJ_OBJECT;
	}
	proclevel++;	/* as when the routine is compiled */
	nb = EnterParamList(fpl, &pr);
	proclevel--;
	SelfParamType = 0;
	FreeNode(fpl);
	if (rtp)
		return func_type(pr, nb, rtp);
	return proc_type(pr, nb);
}

static char *type_name(struct objinfo *oi)
{
	static int anon;
	static char buf[32];

	if (oi->oi_name)
		return oi->oi_name->id_text;
	sprintf(buf, "anon%d", ++anon);
	oi->oi_name = str2idf(buf, 1);
	return oi->oi_name->id_text;
}

void oop_add_method(struct objinfo *oi, struct node *nd, struct type *tp,
		struct scopelist *scl, int mflags)
{
	char buf[512];
	struct idf *mid = nd->nd_IDF;
	struct def *df, *e;
	int func = tp->tp_fund == T_FUNCTION;
	int ext = OopImporting || (mflags & M_ABSTRACT);
	long kind;
	int slot = -1;

	add_method_name(mid);
	sprintf(buf, "%s.%s", type_name(oi), mid->id_text);
	kind = ext ? (func ? D_FUNCTION : D_PROCEDURE)
		: (func ? D_FWFUNCTION : D_FWPROCEDURE);
	if (!(df = define(str2idf(buf, 1), CurrentScope, kind)))
		goto out;
	if (df->df_kind != kind)
	{
		node_error(nd, "method \"%s\" already declared", mid->id_text);
		goto out;
	}
	df->df_type = tp;
	df->prc_vis = scl;
	df->df_flags |= D_SET | D_USED;
	df->prc_owner = oi->oi_rec;
	df->prc_mflags = mflags;
	df->prc_slot = -1;
	if (mflags & M_ABSTRACT)
		df->prc_name = "_pc_abstract";
	else
	{
		static int cnt;
		if (proclevel > 1)
		{
			sprintf(buf, "_%d%s__%s", ++cnt, type_name(oi), mid->id_text);
			C_inp(buf);
		}
		else
		{
			sprintf(buf, "%s__%s", type_name(oi), mid->id_text);
			if (!OopImporting)
				C_exp(buf);
		}
		df->prc_name = strdup(buf);
	}

	e = lookup(mid, oi->oi_scope, D_INUSE);
	if (e && e->df_kind == D_METHOD)
	{
		/* redeclared: an override, or a static method hiding one */
		struct def *old = e->usd_def;
		if (old->prc_slot >= 0 && (mflags & (M_VIRTUAL | M_OVERRIDE)))
			slot = old->prc_slot;
		e->usd_def = df;
		e->df_type = tp;
	}
	else if (e)
	{
		node_error(nd, "\"%s\" already declared", mid->id_text);
		goto out;
	}
	else if ((e = define(mid, oi->oi_scope, D_METHOD)))
	{
		e->usd_def = df;
		e->df_type = tp;
	}
	if (slot < 0 && (mflags & (M_VIRTUAL | M_OVERRIDE)))
		slot = oi->oi_nslots;
	if (slot >= 0)
	{
		add_slot(oi, slot, df);
		oi->oi_virtual = 1;
	}
out:
	FreeNode(nd);
}

static struct idf **propnames;
static int npropnames, maxpropnames;
static struct idf **methnames;
static int nmethnames, maxmethnames;

int oop_is_method_name(struct idf *id)
{
	int i;

	for (i = 0; i < nmethnames; i++)
		if (methnames[i] == id)
			return 1;
	return 0;
}

static void add_method_name(struct idf *id)
{
	if (oop_is_method_name(id))
		return;
	if (nmethnames == maxmethnames)
	{
		maxmethnames = maxmethnames ? 2 * maxmethnames : 32;
		methnames = (struct idf **) realloc(methnames,
				maxmethnames * sizeof(struct idf *));
		if (!methnames)
			fatal("out of memory");
	}
	methnames[nmethnames++] = id;
}

/* Factor: an identifier that is only a method name (New(p, Init)) is
 * not looked up where it is read. */
int oop_skip_lookup(struct node *nd)
{
	return nd->nd_class == Name && oop_is_method_name(nd->nd_IDF)
		&& !find_visible(nd->nd_IDF);
}

int oop_is_property_name(struct idf *id)
{
	int i;

	for (i = 0; i < npropnames; i++)
		if (propnames[i] == id)
			return 1;
	return 0;
}

void oop_property(struct objinfo *oi, struct idf *name, struct type *tp,
		struct idf *rd, struct idf *wr)
{
	if (!oop_is_property_name(name))
	{
		if (npropnames == maxpropnames)
		{
			maxpropnames = maxpropnames ? 2 * maxpropnames : 16;
			propnames = (struct idf **) realloc(propnames,
					maxpropnames * sizeof(struct idf *));
			if (!propnames)
				fatal("out of memory");
		}
		propnames[npropnames++] = name;
	}
	struct def *e = lookup(name, oi->oi_scope, D_INUSE);
	struct def *r = rd ? lookup(rd, oi->oi_scope, D_INUSE) : 0;
	struct def *w = wr ? lookup(wr, oi->oi_scope, D_INUSE) : 0;

	if (rd && !r)
		error("property \"%s\": \"%s\" is not a member", name->id_text, rd->id_text);
	if (wr && !w)
		error("property \"%s\": \"%s\" is not a member", name->id_text, wr->id_text);
	if (e && e->df_kind == D_PROPERTY)
	{
		/* redeclared in a descendant: keep what is not given */
		if (r) e->prop_read = r;
		if (w) e->prop_write = w;
		if (tp) e->df_type = tp;
		return;
	}
	if (!(e = define(name, oi->oi_scope, D_PROPERTY)))
		return;
	if (!tp)
		tp = r ? (r->df_kind == D_METHOD ? ResultType(r->df_type) : r->df_type)
			: error_type;
	e->df_type = tp;
	e->prop_read = r;
	e->prop_write = w;
}

static void emit_vmt(struct objinfo *oi)
{
	static int cnt;
	char buf[300];
	char *nm = type_name(oi);
	int len = strlen(nm);
	label nl = ++data_label;
	struct objinfo *pi = oop_info(oi->oi_parent);
	int i;

	if (len > 255)
		len = 255;
	buf[0] = (char) len;
	memcpy(buf + 1, nm, len);
	C_df_dlb(nl);
	C_rom_scon(buf, (arith) len + 1);

	sprintf(buf, "_vmt%d_%s", ++cnt, nm);
	oi->oi_vmtname = strdup(buf);
	C_ina_dnam(oi->oi_vmtname);
	C_df_dnam(oi->oi_vmtname);
	if (pi && pi->oi_vmtname)
		C_rom_dnam(pi->oi_vmtname, (arith) 0);
	else
		C_rom_icon("0", pointer_size);
	C_rom_dlb(nl, (arith) 0);
	sprintf(buf, "%ld", (long) oi->oi_rec->tp_size);
	C_rom_icon(buf, pointer_size);
	for (i = 0; i < oi->oi_nslots; i++)
	{
		if (oi->oi_slots[i])
			C_rom_pnam(oi->oi_slots[i]->prc_name);
		else
			C_rom_icon("0", pointer_size);
	}
}

struct type *oop_end(struct objinfo *oi, int hasbody)
{
	struct type *rec = oi->oi_rec;
	arith size;

	if (!hasbody && oi->oi_kind == OBJ_CLASS && !oi->oi_parent
	    && oi->oi_nslots == 1 && oi->oi_size == pointer_size
	    && !oi->oi_vmtname)
	{
		/* "TFoo = class;": completed by a later declaration */
		oi->oi_forward = 1;
		return oi->oi_self;
	}
	if (oi->oi_kind == OBJ_OBJECT && oi->oi_virtual && oi->oi_vmtoff < 0)
	{
		oi->oi_size = align(oi->oi_size, pointer_align);
		oi->oi_vmtoff = oi->oi_size;
		oi->oi_size += pointer_size;
	}
	size = oi->oi_size ? oi->oi_size : 1;
	rec->tp_palign = oi->oi_align ? oi->oi_align : 1;
	rec->tp_psize = size;
	rec->tp_align = word_align;
	rec->tp_size = WA(size);
	if (word_size % rec->tp_psize != 0)
	{
		rec->tp_psize = rec->tp_size;
		rec->tp_palign = word_align;
	}
	else if (rec->tp_palign < rec->tp_psize)
		rec->tp_palign = rec->tp_psize;

	if (oi->oi_vmtoff >= 0 && !err_occurred)
		emit_vmt(oi);
	return oi->oi_self;
}

/* "class of T": a class reference is a pointer to a VMT */
struct type *oop_classref_type(void)
{
	return gen_pointer_type;
}

/* procedure T.M: rename the heading to the method's routine and enter
 * self among its parameters.
 */
int oop_impl_name(struct node **pnd, struct idf *mname)
{
	struct def *td = find_visible((*pnd)->nd_IDF);
	struct objinfo *oi = (td && (td->df_kind & (D_TYPE | D_FTYPE)))
		? oop_info(td->df_type) : 0;
	struct def *md;

	if (!oi)
	{
		node_error(*pnd, "\"%s\" is not an object or class type",
			(*pnd)->nd_IDF->id_text);
		return 0;
	}
	md = lookup(mname, oi->oi_scope, D_INUSE);
	if (!md || md->df_kind != D_METHOD || md->usd_def->prc_owner != oi->oi_rec)
	{
		node_error(*pnd, "\"%s\" is not a method of \"%s\"",
			mname->id_text, (*pnd)->nd_IDF->id_text);
		return 0;
	}
	(*pnd)->nd_IDF = md->usd_def->df_idf;
	if (!(md->usd_def->prc_mflags & M_CLASSM))
	{
		SelfParamType = oi->oi_self;
		SelfParamVar = oi->oi_kind == OBJ_OBJECT;
	}
	return 1;
}

void oop_body_begin(struct def *df)
{
	struct mctx *c;
	struct objinfo *oi;
	struct def *self;
	struct scopelist *ms;
	struct withdesig *wds;

	if (nmctx >= MAXMCTX)
		fatal("methods nested too deeply");
	c = &mctx[nmctx++];
	memset(c, 0, sizeof(*c));
	if (!df || !df->prc_owner || (df->prc_mflags & M_CLASSM))
		return;
	oi = oop_info(df->prc_owner);
	c->mc_df = df;
	if (df->prc_mflags & M_CLASSM)
		return;
	self = lookup(str2idf("self", 0), CurrentScope, D_INUSE);
	if (!self)
		return;
	self->df_flags |= D_NOREG;	/* nested procedures reach it */

	/* the members are visible after the parameters and locals */
	c->mc_scl = CurrVis;
	ms = new_scopelist();
	ms->sc_scope = oi->oi_scope;
	ms->next = CurrVis->next;
	CurrVis->next = ms;
	c->mc_members = ms;

	/* a member's designator is self's */
	wds = new_withdesig();
	wds->w_next = WithDesigs;
	WithDesigs = wds;
	wds->w_scope = oi->oi_scope;
	wds->w_node = 0;
	wds->w_level = CurrentScope->sc_level;
	wds->w_desig = InitDesig;
	wds->w_desig.dsg_kind = DSG_PFIXED;
	wds->w_desig.dsg_offset = self->var_off;
	wds->w_desig.dsg_name = 0;
	c->mc_wds = wds;
}

void oop_body_end(struct def *df)
{
	struct mctx *c;

	if (!nmctx)
		return;
	c = &mctx[--nmctx];
	if (c->mc_members)
	{
		c->mc_scl->next = c->mc_members->next;
		free_scopelist(c->mc_members);
	}
	if (c->mc_wds)
	{
		struct withdesig **pw = &WithDesigs;
		while (*pw && *pw != c->mc_wds)
			pw = &(*pw)->w_next;
		if (*pw)
			*pw = c->mc_wds->w_next;
		free_withdesig(c->mc_wds);
	}
}

static struct node *clone(struct node *nd)
{
	struct node *c;

	if (!nd)
		return 0;
	c = MkLeaf(nd->nd_class, &nd->nd_token);
	*c = *nd;
	c->nd_left = clone(nd->nd_left);
	c->nd_right = clone(nd->nd_right);
	return c;
}

static struct node *self_node(struct token *tk)
{
	struct node *nd = MkLeaf(Name, tk);

	nd->nd_IDF = str2idf("self", 0);
	return nd;
}

/* The receiver of an unqualified member: self, or a with statement's
 * record variable. */
static struct node *implicit_receiver(struct def *md, struct token *tk)
{
	struct withdesig *w;

	for (w = WithDesigs; w; w = w->w_next)
		if (w->w_scope == md->df_scope)
			break;
	if (w && w->w_node)
		return clone(w->w_node);
	return self_node(tk);
}

/* Does the receiver denote an object whose type is known exactly (so
 * a virtual method needs no table)? */
static int exact_object(struct node *recv)
{
	if (recv->nd_class == LinkDef || recv->nd_class == Arrsel)
		return 1;
	if (recv->nd_class == Def && recv->nd_def->df_kind == D_VARIABLE
	    && !(recv->nd_def->df_flags & (D_VARPAR | D_VALPAR)))
		return 1;
	return 0;
}

int oop_is_method_ref(struct node *nd)
{
	return (nd->nd_class == Def || nd->nd_class == LinkDef)
		&& nd->nd_def && nd->nd_def->df_kind == D_METHOD;
}

/* expp is a Call whose nd_left is a (checked) Def or LinkDef of a
 * D_METHOD entry: call the routine with the receiver as first argument.
 */
int oop_call(struct node *expp, int inherited)
{
	struct node *left = expp->nd_left;
	struct def *md = left->nd_def;
	struct def *rdf = md->usd_def;
	struct objinfo *oi = oop_info(rdf->prc_owner);
	int is_class = oi ? oi->oi_kind == OBJ_CLASS
		: (rdf->df_scope == PervasiveScope);
	struct node *recv;
	struct node *fn;
	int exact = 0;
	int qualified = left->nd_class == LinkDef;

	if (qualified)
	{
		recv = left->nd_left;
		left->nd_left = NULLNODE;
		if (is_class)
		{
			if (recv->nd_class == Arrow)
			{
				struct node *p = recv->nd_right;
				recv->nd_right = NULLNODE;
				FreeNode(recv);
				recv = p;
			}
		}
		else
			exact = exact_object(recv);
	}
	else
	{
		recv = implicit_receiver(md, &left->nd_token);
		if (!recv)
			return 0;
		if (is_class && recv->nd_class == Arrow)
		{
			struct node *p = recv->nd_right;
			recv->nd_right = NULLNODE;
			FreeNode(recv);
			recv = p;
		}
	}

	fn = MkLeaf(Def, &left->nd_token);
	fn->nd_def = rdf;
	fn->nd_type = rdf->df_type;
	FreeNode(left);
	expp->nd_left = fn;
	if (rdf->prc_mflags & M_CLASSM)
		FreeNode(recv);
	else
	{
		struct node *a = MkNode(Link, recv, expp->nd_right, &fn->nd_token);
		a->nd_symb = ',';
		expp->nd_right = a;
	}

	if (rdf->prc_slot >= 0 && !inherited && !exact)
	{
		expp->nd_oop = OOP_VIRTUAL;
		expp->nd_slot = rdf->prc_slot;
		expp->nd_otype = rdf->prc_owner;
	}
	else if ((rdf->prc_mflags & M_CTOR) && !inherited && qualified
	    && oi && oi->oi_kind == OBJ_OBJECT)
	{
		/* obj.Init(...): the object gets its own type's VMT */
		struct objinfo *ri = oop_info(recv->nd_type);
		if (ri && ri->oi_vmtoff >= 0)
		{
			expp->nd_oop = OOP_SETVMT;
			expp->nd_otype = ri->oi_rec;
		}
	}
	return 1;
}

/* An expression names a method without calling it explicitly
 * (obj.Size, or Size inside a method): make it a call. */
int oop_method_value(struct node *expp)
{
	struct node *l = MkLeaf(expp->nd_class, &expp->nd_token);

	*l = *expp;
	expp->nd_class = Call;
	expp->nd_symb = '(';
	expp->nd_left = l;
	expp->nd_right = NULLNODE;
	expp->nd_type = error_type;
	return 1;
}

/* inherited [Name [(args)]]: a static call of the parent's method */
struct node *oop_inherited(struct node *name, struct node *args)
{
	struct mctx *c = nmctx ? &mctx[nmctx - 1] : 0;
	struct objinfo *oi, *pi;
	struct idf *mid;
	struct def *md;
	struct node *call, *fn, *a;
	char *dotp;

	if (!c || !c->mc_df)
	{
		error("\"inherited\" outside a method");
		goto fail;
	}
	oi = oop_info(c->mc_df->prc_owner);
	pi = oi ? oop_info(oi->oi_parent) : 0;
	if (name)
		mid = name->nd_IDF;
	else
	{
		dotp = strchr(c->mc_df->df_idf->id_text, '.');
		mid = str2idf(dotp ? dotp + 1 : c->mc_df->df_idf->id_text, 1);
	}
	md = 0;
	if (pi)
		md = lookup(mid, pi->oi_scope, D_INUSE);
	else if (oi && oi->oi_kind == OBJ_CLASS)
	{
		/* the parent is TObject (or a library class) */
		struct def *own = lookup(mid, oi->oi_scope, D_INUSE);
		if (own && own->df_kind == D_METHOD
		    && own->usd_def->df_scope == PervasiveScope)
			md = own;
	}
	if (!md || md->df_kind != D_METHOD)
	{
		/* nothing to inherit: TP/FPC accept this without a call */
		if (name && pi)
			error("\"%s\" is not a method of the parent type", mid->id_text);
		goto fail;
	}
	if (!name && !args)
	{
		/* inherited; passes the method's own parameters */
		struct paramlist *pr = ParamList(c->mc_df->df_type);
		struct node **pa = &args;
		if (pr && !(c->mc_df->prc_mflags & M_CLASSM))
			pr = pr->next;
		for (; pr; pr = pr->next)
		{
			struct node *n = MkLeaf(Name, &dot);
			n->nd_IDF = pr->par_def->df_idf;
			*pa = MkNode(Link, n, NULLNODE, &dot);
			(*pa)->nd_symb = ',';
			pa = &(*pa)->nd_right;
		}
	}
	fn = MkLeaf(Def, &dot);
	fn->nd_def = md->usd_def;
	fn->nd_type = md->usd_def->df_type;
	call = MkNode(Call, fn, args, &dot);
	call->nd_symb = '(';
	if (!(md->usd_def->prc_mflags & M_CLASSM))
	{
		a = MkNode(Link, self_node(&dot), call->nd_right, &dot);
		a->nd_symb = ',';
		call->nd_right = a;
	}
	if (name)
		FreeNode(name);
	return call;
fail:
	if (name)
		FreeNode(name);
	if (args)
		FreeNode(args);
	return 0;
}

/* Reading a property (a Def or LinkDef of a D_PROPERTY entry). */
int oop_property_read(struct node *expp)
{
	struct def *p = expp->nd_def;
	struct def *r = p->prop_read;

	if (!r)
	{
		node_error(expp, "property \"%s\" cannot be read", p->df_idf->id_text);
		return 0;
	}
	expp->nd_def = r;
	expp->nd_type = r->df_type;
	if (r->df_kind == D_METHOD)
		return oop_method_value(expp);
	return 1;
}

/* left := right where left names a property with a write method:
 * turn left into the call (left is a checked Def or LinkDef). */
int oop_property_assign(struct node *left, struct node *right)
{
	struct def *p = left->nd_def;
	struct def *w = p->prop_write;
	struct node *a;

	if (!w)
	{
		node_error(left, "property \"%s\" cannot be written", p->df_idf->id_text);
		return 0;
	}
	if (w->df_kind != D_METHOD)
	{
		left->nd_def = w;
		left->nd_type = w->df_type;
		return 1;
	}
	left->nd_def = w;
	left->nd_type = w->df_type;
	oop_method_value(left);
	a = MkNode(Link, right, NULLNODE, &left->nd_token);
	a->nd_symb = ',';
	left->nd_right = a;
	return 2;
}

/* Is actual (a record, object pointer or class) the formal type or
 * derived from it? */
int oop_derived(struct type *a, struct type *f)
{
	struct objinfo *ai, *fi;

	if (!a || !f)
		return 0;
	if (a->tp_fund == T_POINTER && f->tp_fund == T_POINTER)
	{
		a = a->next;
		f = f->next;
		if (!a || !f)
			return 0;
	}
	ai = oop_info(a);
	fi = oop_info(f);
	if (!ai || !fi)
		return 0;
	for (; ai; ai = oop_info(ai->oi_parent))
		if (ai->oi_rec == fi->oi_rec)
			return 1;
	return 0;
}

/* Code before the parameters of a method call. */
void oop_code_call_pre(struct node *nd)
{
	struct objinfo *oi;

	if (nd->nd_oop != OOP_SETVMT)
		return;
	oi = oop_info(nd->nd_otype);
	if (!oi || oi->oi_vmtoff < 0 || !oi->oi_vmtname)
		return;
	C_lae_dnam(oi->oi_vmtname, (arith) 0);
	CodeDAddress(nd->nd_right->nd_left);
	C_adp(oi->oi_vmtoff);
	C_sti(pointer_size);
}

/* The call itself, after the parameters (self on top): returns 1 if
 * done. */
int oop_code_call(struct node *nd, arith nbpar)
{
	struct objinfo *oi;

	if (nd->nd_oop != OOP_VIRTUAL)
		return 0;
	oi = oop_info(nd->nd_otype);
	C_dup(pointer_size);
	if (oi && oi->oi_vmtoff)
		C_adp(oi->oi_vmtoff);
	C_loi(pointer_size);
	C_adp((arith) (VMT_HDR + nd->nd_slot) * pointer_size);
	C_loi(pointer_size);
	C_cai();
	C_asp(nbpar);
	return 1;
}
