/* Bounded native MINIX68K application-ABI pilot.  See Copyright in the ACK
 * root.  This is not a MINIX kernel or a general operating-system emulator.
 *
 * The loader consumes the exact plat/minix68k/cv output and the startup stack
 * expected by plat/minix68k/boot.s.  Its syscall subset is synchronous BOTH
 * messaging for console WRITE, CLOSE and LSEEK, BRK and EXIT. SIGNAL returns
 * guest ENOSYS. Other unsupported operations fail the run.
 * The unmodified vendored Musashi engine has its own MIT notice; the existing
 * build also includes SoftFloat 2b with its separate upstream notice.
 */
#include <errno.h>
#include <inttypes.h>
#include <limits.h>
#include <setjmp.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>

#include "m68k.h"
#include "sim.h"

#define ADDRESS_TOP UINT32_C(0x1000000)
#define MIN_LOAD_BASE UINT32_C(0x10000)
#define TRAP_RETURN UINT32_C(0x800)
#define MIN_STACK_BYTES UINT32_C(4096)
#define MAX_IMAGE_BYTES (UINT32_C(32) * 1024 * 1024)
#define MESSAGE_BYTES 26
#define MINIX_EBADF 9
#define MINIX_ESPIPE 29
#define MINIX_ENOSYS 38

static jmp_buf stopped;
static unsigned char* memory;
static unsigned char* input_image;
static uint32_t load_base = MIN_LOAD_BASE;
static uint32_t text_bytes, data_bytes, bss_bytes, total_bytes;
static uint32_t entry_point, initial_sp, initial_break, current_break;
static uint32_t heap_limit;
static uint64_t relocations, instructions, stdout_bytes, stderr_bytes;
static uint64_t max_instructions = UINT64_C(10000000);
static uint64_t max_output_bytes = UINT64_C(1048576);
static uint8_t console_open[] = {1, 1, 1};
static int guest_exited, guest_exit;
static int resetting, trap_return_pending;
static uint32_t active_pc;
static uint16_t active_opcode;
static const char* error_code;
static const char* error_message;
static const char* result_path;
static unsigned int error_address;
static int has_error_address;

static void fail(const char* code, const char* message)
{
    error_code = code;
    error_message = message;
    longjmp(stopped, 1);
}

static void fail_address(const char* code, const char* message, uint32_t address)
{
    error_address = address;
    has_error_address = 1;
    fail(code, message);
}

static uint32_t read_be32(const unsigned char* bytes)
{
    return ((uint32_t)bytes[0] << 24) | ((uint32_t)bytes[1] << 16)
        | ((uint32_t)bytes[2] << 8) | bytes[3];
}

static void write_be32(unsigned char* bytes, uint32_t value)
{
    bytes[0] = value >> 24;
    bytes[1] = value >> 16;
    bytes[2] = value >> 8;
    bytes[3] = value;
}

/* Check the entire span, including overflow, before touching host memory. */
static unsigned char* span(uint32_t address, uint32_t bytes)
{
    if (address < load_base || bytes > total_bytes
        || address - load_base > total_bytes - bytes)
        fail_address("MEMORY", "guest memory access is outside the allocation", address);
    return memory + (address - load_base);
}

static uint16_t get16(uint32_t address)
{
    unsigned char* p;
    if (address & 1)
        fail_address("ALIGNMENT", "unaligned guest word access", address);
    p = span(address, 2);
    return (uint16_t)(((uint16_t)p[0] << 8) | p[1]);
}

static uint32_t get32(uint32_t address)
{
    if (address & 1)
        fail_address("ALIGNMENT", "unaligned guest long access", address);
    return read_be32(span(address, 4));
}

static void put16(uint32_t address, uint16_t value)
{
    unsigned char* p;
    if (address & 1)
        fail_address("ALIGNMENT", "unaligned guest word access", address);
    p = span(address, 2);
    p[0] = value >> 8;
    p[1] = value;
}

static void put32(uint32_t address, uint32_t value)
{
    if (address & 1)
        fail_address("ALIGNMENT", "unaligned guest long access", address);
    write_be32(span(address, 4), value);
}

/* Target layout comes from minix/type.h under the minix68k 2/4 ABI, not from
 * host C struct alignment.  m_source/m_type are at 0/2, m1 ints at 4/6/8,
 * m1 pointers at 10/14/18; m2_p1 is at 18. */
static void message_call(void)
{
    uint16_t operation = m68k_get_reg(NULL, M68K_REG_D0);
    uint16_t destination = m68k_get_reg(NULL, M68K_REG_D1);
    uint32_t message = m68k_get_reg(NULL, M68K_REG_A0);
    uint16_t call;
    if (operation != 3)
        fail("UNSUPPORTED_IPC", "only synchronous BOTH messaging is implemented");
    span(message, MESSAGE_BYTES);
    call = get16(message + 2);
    if (destination == 0 && call == 1) /* MM: EXIT */
    {
        guest_exit = (int16_t)get16(message + 4);
        guest_exited = 1;
        longjmp(stopped, 1);
    }
    if (destination == 1 && call == 4) /* FS: WRITE */
    {
        uint16_t fd = get16(message + 4);
        uint16_t count = get16(message + 6);
        uint32_t address = get32(message + 10);
        unsigned char* bytes;
        size_t written;
        FILE* output;
        if (fd != 1 && fd != 2)
            fail("UNSUPPORTED_FD", "WRITE supports only guest stdout and stderr");
        if (!console_open[fd])
        {
            put16(message + 2, (uint16_t)-MINIX_EBADF);
            goto reply;
        }
        if (count > INT16_MAX)
            fail("SYSCALL_ARGUMENT", "WRITE count exceeds the signed target reply range");
        if ((uint64_t)count > max_output_bytes - stdout_bytes - stderr_bytes)
            fail("OUTPUT_LIMIT", "guest output exceeded the configured byte limit");
        bytes = count ? span(address, count) : NULL;
        output = fd == 1 ? stdout : stderr;
        written = count ? fwrite(bytes, 1, count, output) : 0;
        if (fd == 1)
            stdout_bytes += written;
        else
            stderr_bytes += written;
        if (written != count || fflush(output) != 0)
            fail("HOST_IO", "cannot write guest console bytes");
        put16(message + 2, count);
    }
    else if (destination == 1 && (call == 6 || call == 19)) /* FS: CLOSE or LSEEK */
    {
        uint16_t fd = get16(message + 4);
        if (fd >= sizeof console_open || !console_open[fd])
            put16(message + 2, (uint16_t)-MINIX_EBADF);
        else if (call == 6)
        {
            console_open[fd] = 0;
            put16(message + 2, 0);
        }
        else
            put16(message + 2, (uint16_t)-MINIX_ESPIPE);
    }
    else if (destination == 0 && call == 17) /* MM: BRK */
    {
        uint32_t requested = get32(message + 10);
        if (requested < initial_break || requested > heap_limit)
        {
            /* MINIX ENOMEM=12; libc converts this target error to errno. */
            put16(message + 2, (uint16_t)-12);
        }
        else
        {
            if (requested > current_break)
                memset(span(current_break, requested - current_break), 0,
                    requested - current_break);
            current_break = requested;
            put16(message + 2, 0);
            put32(message + 18, current_break);
        }
    }
    else if (destination == 0 && call == 48) /* MM: SIGNAL */
        put16(message + 2, (uint16_t)-MINIX_ENOSYS);
    else
        fail("UNSUPPORTED_SYSCALL", "unsupported MINIX destination or syscall");
reply:
    put16(message, destination);
    m68k_set_reg(M68K_REG_D0, 0);
}

unsigned int cpu_read_byte(unsigned int address)
{
    return *span(address, 1);
}

unsigned int cpu_read_word(unsigned int address)
{
    if (address == TRAP_RETURN && active_pc == TRAP_RETURN)
        return 0x4e73; /* RTE after the real trap exception frame. */
    return get16(address);
}

unsigned int cpu_read_long(unsigned int address)
{
    if (resetting && address == 0)
        return initial_sp;
    if (resetting && address == 4)
        return entry_point;
    if (address == 0x80) /* TRAP #0 vector fetch */
    {
        if (active_opcode != 0x4e40)
            fail_address("MEMORY", "guest read of reserved trap vector", address);
        message_call();
        trap_return_pending = 1;
        return TRAP_RETURN;
    }
    if (address >= 8 && address < 0x400 && !(address & 3))
        fail_address("UNSUPPORTED_TRAP", "unsupported CPU exception or trap vector", address);
    return get32(address);
}

unsigned int cpu_read_word_dasm(unsigned int address)
{
    return cpu_read_word(address);
}

unsigned int cpu_read_long_dasm(unsigned int address)
{
    return cpu_read_long(address);
}

void cpu_write_byte(unsigned int address, unsigned int value)
{
    *span(address, 1) = value;
}

void cpu_write_word(unsigned int address, unsigned int value)
{
    put16(address, value);
}

void cpu_write_long(unsigned int address, unsigned int value)
{
    put32(address, value);
}

void cpu_instr_callback(int pc)
{
    uint32_t address = (uint32_t)pc;
    if (instructions == max_instructions)
        fail("INSTRUCTION_LIMIT", "guest exceeded the configured instruction limit");
    instructions++;
    active_pc = address;
    if (address == TRAP_RETURN)
    {
        if (!trap_return_pending)
            fail_address("UNSUPPORTED_TRAP", "entry into reserved trap-return code", address);
        trap_return_pending = 0;
        active_opcode = 0x4e73;
    }
    else
        active_opcode = get16(address);
}

static void relocate(uint32_t offset)
{
    uint32_t initialized = text_bytes + data_bytes;
    uint32_t value;
    if (offset == 0 || (offset & 1) || initialized < 4 || offset > initialized - 4)
        fail("RELOCATION", "relocation does not address an aligned initialized long");
    value = read_be32(memory + offset);
    if (value >= total_bytes || value > UINT32_MAX - load_base)
        fail("RELOCATION", "relocated pointer is outside the guest allocation");
    write_be32(memory + offset, value + load_base);
    relocations++;
}

static void load_image(const char* path)
{
    FILE* input = fopen(path, "rb");
    unsigned char* image;
    long measured;
    size_t bytes, payload, position;
    uint32_t initialized, allocated, entry_offset, offset;
    if (!input)
        fail("IMAGE_IO", "cannot open executable");
    if (fseek(input, 0, SEEK_END) != 0 || (measured = ftell(input)) < 0
        || measured > MAX_IMAGE_BYTES || fseek(input, 0, SEEK_SET) != 0)
    {
        fclose(input);
        fail("IMAGE_SIZE", "executable size is unavailable or exceeds the loader limit");
    }
    bytes = (size_t)measured;
    image = input_image = malloc(bytes ? bytes : 1);
    if (!image)
    {
        fclose(input);
        fail("HOST_MEMORY", "cannot allocate executable input");
    }
    if (fread(image, 1, bytes, input) != bytes)
    {
        fclose(input);
        free(image);
        input_image = NULL;
        fail("IMAGE_IO", "cannot read complete executable");
    }
    fclose(input);
    /* Accept only the converter's actual format.  Its first byte is 0x04,
     * despite the historical a.out.h alternative A_M68K value of 0x0b. */
    if (bytes < 36 || read_be32(image) != UINT32_C(0x04100301)
        || read_be32(image + 4) != 32 || read_be32(image + 28) != 0)
        fail("HEADER", "unsupported or truncated ACK MINIX68K header");
    text_bytes = read_be32(image + 8);
    data_bytes = read_be32(image + 12);
    bss_bytes = read_be32(image + 16);
    entry_offset = read_be32(image + 20);
    total_bytes = read_be32(image + 24);
    if (text_bytes < 2 || (text_bytes & 1) || (data_bytes & 1)
        || text_bytes > total_bytes || data_bytes > total_bytes - text_bytes
        || bss_bytes > total_bytes - text_bytes - data_bytes
        || total_bytes > ADDRESS_TOP - load_base || total_bytes < MIN_STACK_BYTES
        || (total_bytes & 1) || entry_offset != 0)
        fail("HEADER", "invalid segment sizes, allocation or entry point");
    initialized = text_bytes + data_bytes;
    allocated = initialized + bss_bytes;
    if (allocated > total_bytes - MIN_STACK_BYTES)
        fail("HEADER", "allocation does not reserve the pilot's minimum stack space");
    payload = (size_t)32 + initialized;
    if (payload > bytes || bytes - payload < 4)
        fail("HEADER", "truncated initialized segments or relocation header");
    memory = calloc(total_bytes, 1);
    if (!memory)
        fail("HOST_MEMORY", "cannot allocate guest memory");
    memcpy(memory, image + 32, initialized);
    offset = read_be32(image + payload);
    position = payload + 4;
    if (offset)
    {
        int extended = 0;
        relocate(offset);
        for (;;)
        {
            unsigned int delta;
            if (position == bytes)
                fail("RELOCATION", "unterminated relocation stream");
            delta = image[position++];
            if (!delta)
            {
                if (extended)
                    fail("RELOCATION", "relocation stream ends after an extension");
                break;
            }
            if (delta != 1 && (delta & 1))
                fail("RELOCATION", "odd relocation delta");
            delta = delta == 1 ? 254 : delta;
            if (offset > UINT32_MAX - delta)
                fail("RELOCATION", "relocation offset overflow");
            offset += delta;
            if (image[position - 1] != 1)
            {
                relocate(offset);
                extended = 0;
            }
            else if (offset >= initialized)
                fail("RELOCATION", "relocation extension exceeds initialized segments");
            else
                extended = 1;
        }
    }
    if (position != bytes)
        fail("RELOCATION", "trailing bytes after the relocation stream");
    free(image);
    input_image = NULL;
    entry_point = load_base;
    initial_break = current_break = load_base + allocated;
    heap_limit = load_base + total_bytes - MIN_STACK_BYTES;

    /* argc=1, argv[0], argv terminator, environment terminator, then a short
     * argument string.  boot.s writes a zero long immediately before argv[0]
     * and rewrites this vector into its own 16-bit-argc calling convention. */
    initial_sp = load_base + total_bytes - 32;
    put32(initial_sp, 1);
    put32(initial_sp + 4, initial_sp + 16);
    put32(initial_sp + 8, 0);
    put32(initial_sp + 12, 0);
    memcpy(span(initial_sp + 16, 8), "program", 8);
}

static uint64_t number(const char* value)
{
    char* end;
    unsigned long long parsed;
    if (value[0] < '0' || value[0] > '9')
        fail("ARGUMENT", "invalid numeric option");
    errno = 0;
    parsed = strtoull(value, &end, 0);
    if (errno || *end || !parsed)
        fail("ARGUMENT", "invalid numeric option");
    return (uint64_t)parsed;
}

static void json_string(FILE* output, const char* string)
{
    const unsigned char* p = (const unsigned char*)string;
    fputc('"', output);
    while (*p)
    {
        unsigned int c = *p++;
        if (c == '"' || c == '\\')
            fprintf(output, "\\%c", c);
        else if (c < 32)
            fprintf(output, "\\u%04x", c);
        else
            fputc(c, output);
    }
    fputc('"', output);
}

static int write_result(void)
{
    FILE* output = result_path ? fopen(result_path, "w") : NULL;
    if (!output)
    {
        fputs("MINIX68K pilot cannot create its required result file\n", stderr);
        return 2;
    }
    fprintf(output, "{\n  \"schemaVersion\": 1,\n  \"cpu\": \"m68000\",\n"
        "  \"status\": \"%s\",\n  \"guestExit\": ", guest_exited ? "exited" : "error");
    if (guest_exited)
        fprintf(output, "%d", guest_exit);
    else
        fputs("null", output);
    fprintf(output, ",\n  \"instructions\": %" PRIu64 ",\n"
        "  \"maxInstructions\": %" PRIu64 ",\n"
        "  \"maxOutputBytes\": %" PRIu64 ",\n"
        "  \"stdoutBytes\": %" PRIu64 ",\n  \"stderrBytes\": %" PRIu64 ",\n"
        "  \"loader\": {\"loadBase\": %" PRIu32 ", \"entryPoint\": %" PRIu32
        ", \"textBytes\": %" PRIu32 ", \"dataBytes\": %" PRIu32
        ", \"bssBytes\": %" PRIu32 ", \"totalBytes\": %" PRIu32
        ", \"relocations\": %" PRIu64 ", \"initialStackPointer\": %" PRIu32
        ", \"initialBreak\": %" PRIu32 ", \"finalBreak\": %" PRIu32 "},\n"
        "  \"error\": ", instructions, max_instructions, max_output_bytes,
        stdout_bytes, stderr_bytes, load_base, entry_point, text_bytes, data_bytes,
        bss_bytes, total_bytes, relocations, initial_sp, initial_break, current_break);
    if (!guest_exited)
    {
        fputs("{\"code\": ", output);
        json_string(output, error_code ? error_code : "INTERNAL");
        fputs(", \"message\": ", output);
        json_string(output, error_message ? error_message : "guest did not terminate");
        if (has_error_address)
            fprintf(output, ", \"address\": %u", error_address);
        fputc('}', output);
    }
    else
        fputs("null", output);
    fputs("\n}\n", output);
    if (fclose(output) != 0)
    {
        fputs("MINIX68K pilot cannot complete its result file\n", stderr);
        return 2;
    }
    return guest_exited ? (guest_exit != 0) : 2;
}

int main(int argc, char** argv)
{
    const char* volatile executable = NULL;
    int i, result;
    /* Find the result path first so malformed subsequent options can still
     * produce a machine-readable failure. */
    for (i = 1; i + 1 < argc; i++)
        if (strcmp(argv[i], "--result") == 0)
            result_path = argv[i + 1];
    if (setjmp(stopped) == 0)
    {
        unsigned int seen = 0;
        for (i = 1; i < argc; i++)
        {
            unsigned int bit = 0;
            const char* option = argv[i];
            if (strcmp(option, "--result") == 0)
                bit = 1;
            else if (strcmp(option, "--max-instructions") == 0)
                bit = 2;
            else if (strcmp(option, "--load-base") == 0)
                bit = 4;
            else if (strcmp(option, "--max-output-bytes") == 0)
                bit = 8;
            if (bit)
            {
                uint64_t value;
                if ((seen & bit) || i + 1 == argc)
                    fail("ARGUMENT", "missing or duplicate option value");
                seen |= bit;
                i++;
                if (bit == 1)
                    continue;
                value = number(argv[i]);
                if (bit == 2)
                    max_instructions = value;
                else if (bit == 8)
                    max_output_bytes = value;
                else
                {
                    if (value < MIN_LOAD_BASE || value >= ADDRESS_TOP || (value & 1))
                        fail("ARGUMENT", "load base must be an even 24-bit address at least 65536");
                    load_base = (uint32_t)value;
                }
            }
            else if (option[0] == '-' || executable)
                fail("ARGUMENT", "unexpected argument");
            else
                executable = option;
        }
        if (!result_path || !executable)
            fail("ARGUMENT", "--result PATH and one executable are required");
        {
            struct stat executable_stat, result_stat;
            if (stat(executable, &executable_stat) == 0 && stat(result_path, &result_stat) == 0
                && executable_stat.st_dev == result_stat.st_dev
                && executable_stat.st_ino == result_stat.st_ino)
            {
                result_path = NULL;
                fail("ARGUMENT", "result file must not overwrite the executable");
            }
        }
        load_image(executable);
        m68k_init();
        m68k_set_cpu_type(M68K_CPU_TYPE_68000);
        resetting = 1;
        m68k_pulse_reset();
        resetting = 0;
        for (;;)
        {
            uint64_t before = instructions;
            m68k_execute(10000);
            if (instructions == before)
                fail("CPU_STOPPED", "CPU stopped without a guest EXIT message");
        }
    }
    result = write_result();
    free(input_image);
    free(memory);
    return result;
}
