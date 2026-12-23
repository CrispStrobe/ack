#define RCSID4 "$Id$"

/*
 * (c) copyright 1987 by the Vrije Universiteit, Amsterdam, The Netherlands.
 * See the copyright notice in the ACK home directory, in the file "Copyright".
 *
 */

/*
 * Motorola 6800 parsing rules
 */

expr
        :       expr    EXTENSION       
                        { $$.val = ($1.val >> $2) & 0xFF;
#ifdef RELOCATION
                          $$.typ = $1.typ;
                          if (($1.typ & S_TYP) != S_ABS) {
                                /* Relocatable .l is fine: led adds the symbol's
                                 * address to the byte and keeps the low byte.
                                 * .h needs a byte-half relocation, and the
                                 * offset lives in the byte.  Offsets up to 255
                                 * use RELO1HC, which adds the byte to the
                                 * symbol or section and takes the high byte,
                                 * so the carry is exact; page-aligned offsets
                                 * use RELO1HI.  A larger offset in a section
                                 * (local label) also uses RELO1HI, which is
                                 * exact if the module's part of that section
                                 * starts on a page: page_align() asks for
                                 * that, and led refuses the link otherwise.
                                 * For a symbol that led resolves by name
                                 * (undefined external or common) it cannot be
                                 * expressed, and is refused. */
                                if ($2 == 8) {
                                  if (($1.typ & S_TYP) == S_UND
                                      || ($1.typ & S_COM)) {
                                        if ($1.val < 0 || $1.val > 0xFFFF)
                                                serror("offset out of range for "
                                                       "a high-byte relocation");
                                        else if (($1.val & 0xFF) == 0) {
                                                $$.val = ($1.val >> 8) & 0xFF;
                                                $$.typ |= S_HBYTE;
                                        } else if ($1.val <= 0xFF) {
                                                $$.val = $1.val;
                                                $$.typ |= S_HCAR;
                                        } else
                                                serror("high byte of an external "
                                                       "symbol plus an unaligned "
                                                       "offset above 255 cannot "
                                                       "be relocated");
                                  } else if ($1.val >= 0 && $1.val <= 0xFF) {
                                        $$.val = $1.val;
                                        $$.typ |= S_HCAR;
                                  } else {
                                        page_align($1.typ);
                                        $$.typ |= S_HBYTE;
                                  }
                                }
                          }
#else
                          $$.typ = $1.typ;  /* Even if $1.typ is relocatable, it should be   */
                                            /* absolute by the final pass.                   */
#endif /* RELOCATION */
                        }
        ;
operation
	:
		NOARG
			{	emit1($1);}
	|
		BRANCH expr
			{	branch($1,$2);}
	|
		XOP '#' expr
			{	emit1($1 - 0x20);
				switch ($1 & 0x0F) {
				case 0x03:
				case 0x0C:
				case 0x0E:
#ifdef RELOCATION
					if (rflag != 0 && PASS_RELO)
						newrelo($3.typ, RELO2|RELBR);
#endif
					emit2($3.val);
					break;
				default:
#ifdef RELOCATION
					relo_byte($3, RELO1);
#endif
					emit1($3.val);
				}
			}
	|
		XOP '<' expr
			{	emit1($1 - 0x10);
#ifdef RELOCATION
				relo_byte($3, RELO1);
#endif
				emit1($3.val);
			}
	|
		memref expr
			{	emit1($1 + 0x10);
#ifdef RELOCATION
				if (rflag != 0 && PASS_RELO)
					newrelo($2.typ, RELO2|RELBR);
#endif
				emit2($2.val);
			}
	|
		memref expr ',' X
			{	emit1($1);
#ifdef RELOCATION
				relo_byte($2, RELO1);
#endif
				emit1($2.val);
			}
	;
memref	:
		AOP
	|
		XOP
	;
