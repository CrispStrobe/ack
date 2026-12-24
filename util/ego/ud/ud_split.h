/* Copyright (c) 2026 the ACK contributors. See the file "Copyright". */

/* S P L I T   D O U B L E - W O R D   V A R I A B L E S */

void split_doubles(proc_p p);
/*
 * Turn every double-word integer variable of p that
 * may be kept in a register into two single-word ones.
 */
