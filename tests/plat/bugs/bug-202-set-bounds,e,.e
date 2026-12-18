#
    mes 2, EM_WSIZE, EM_PSIZE

    exp $_m_a_i_n
    pro $_m_a_i_n, 0

    /* Ignore ESET (trap 2): bit numbers outside the set must still be safe. */
    loc 4
    sim

    /* INN with a bit number beyond a word-sized set reads 0, not memory
       further up the stack (five words of marker data sit above the set). */
    loc -1
    loc -1
    loc -1
    loc -1
    loc -1
    loc 0                 /* the word-sized set */
    loc 8*EM_WSIZE + 8    /* bit number out of range */
    inn EM_WSIZE
    zeq *1
    loc __LINE__
    cal $fail
    asp 4
1
    asp EM_WSIZE*5

    /* INN with a negative bit number reads 0 even though that bit is set. */
    loc 7                 /* bit 7 */
    loe word              /* implicit set size = word size */
    set
    loc -1
    inn EM_WSIZE
    zeq *2
    loc __LINE__
    cal $fail
    asp 4
2

    /* SET with an ignored out-of-range bit leaves stack memory beyond the
       new set untouched; the marker word must keep its value. */
    loc -1
    loc -1
    loc -1
    loc -1
    loc -1
    loc 8*EM_WSIZE + 8
    loe word
    set
    asp EM_WSIZE          /* drop the created set */
    loc -1
    cmu EM_WSIZE
    zeq *3
    loc __LINE__
    cal $fail
    asp 4
3
    asp EM_WSIZE*4

    cal $finished
    end

word
    rom EM_WSIZE
