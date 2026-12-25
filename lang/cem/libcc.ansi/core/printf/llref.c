/*
 * llref.c - links a formatter that has long long; see doprnt.c.
 */
extern void _doprnt_any(void);

void (*const _doprnt_ll)(void) = _doprnt_any;
