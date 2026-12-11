typedef void (*store_fn)(int *, int);
typedef int *(*relay_fn)(int, int *);
typedef int (*load_fn)(int *);
typedef char check_model[(sizeof(int) == 4 && sizeof(store_fn) == 8) ? 1 : -1];

int w5_target = 19;
int *volatile w5_slot = &w5_target;

void w5_store(int *p, int value) { *p = value; }
int *w5_return_pointer(int tag, int *p) { return p; }
int w5_read(int *p) { return *p; }
int w5_read_other(int *p) { return 91; }

store_fn volatile w5_store_slot = w5_store;
relay_fn volatile w5_relay_slot = w5_return_pointer;
#ifdef W5_OTHER_CALLEE
load_fn volatile w5_read_slot = w5_read_other;
#else
load_fn volatile w5_read_slot = w5_read;
#endif

int w5_probe(void)
{
    w5_store_slot(w5_slot, 73);
    return w5_read_slot(w5_relay_slot(17, w5_slot));
}
