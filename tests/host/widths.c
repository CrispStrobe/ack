/* Host ABI and archive field probe. scripts/test-host-widths.py checks the
 * measured widths and independently encodes the bytes emitted here. */
#include <limits.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "arch.h"
#include "out.h"
#include "ranlib.h"
#include "object.h"
#include "em_arith.h"
#include "em_label.h"
#include "util/ego/share/types.h"
#include "util/ego/sr/sr_word.h"

#define CHECK(expr) do { if (!(expr)) { fprintf(stderr, "failed: %s\n", #expr); exit(1); } } while (0)

static int errors;

void rd_fatal(void)
{
    errors++;
}

void wr_fatal(void)
{
    exit(1);
}

/* Use a header alone to exercise the host seek limit. There is no large
 * allocation, the reader must reject overflow before seeking. */
static void check_extent(FILE* fp, uint32_t emitted, int rejected)
{
    unsigned char bytes[SZ_HEAD] = { 2, 2, 1, 0, HF_WIDE };
    struct outhead head;
    for (int i = 0; i != 4; ++i)
        bytes[12 + i] = (unsigned char)(emitted >> (i * 8));
    rewind(fp);
    CHECK(fwrite(bytes, 1, sizeof(bytes), fp) == sizeof(bytes));
    rewind(fp);
    CHECK(rd_fdopen(fp));
    errors = 0;
    rd_ohead_wide(&head);
    CHECK(errors == rejected);
    CHECK(head.oh_nemit == emitted);
}

/* Decode an unnamed symbol followed by a named symbol. Supply the name
 * records only, without allocating a string area at the declared offset.
 * The high-bit value is a file position for on_foff and ordinary target
 * data for on_valu. Test the in-place expansion to host-sized records. */
static void check_name(FILE* fp, uint32_t position)
{
    unsigned char bytes[SZ_HEAD + 2 * SZ_NAME] = { 2, 2 };
    struct outhead head;
    struct outname names[2];
    const int rejected = LONG_MAX == INT32_MAX && position > INT32_MAX;
    bytes[10] = 2;
    bytes[SZ_HEAD + 4] = S_MIN;
    bytes[SZ_HEAD + 5] = S_SCT >> 8;
    bytes[SZ_HEAD + SZ_NAME + 4] = S_EXT | S_ABS;
    for (int i = 0; i != 4; ++i) {
        bytes[SZ_HEAD + SZ_NAME + i] = (unsigned char)(position >> (i * 8));
        bytes[SZ_HEAD + SZ_NAME + 8 + i] = (unsigned char)(UINT32_C(0x89abcdef) >> (i * 8));
    }
    rewind(fp);
    CHECK(fwrite(bytes, 1, sizeof(bytes), fp) == sizeof(bytes));
    rewind(fp);
    CHECK(rd_fdopen(fp));
    errors = 0;
    rd_ohead(&head);
    CHECK(!errors && head.oh_nname == 2);
    rd_name(names, 2);
    CHECK(errors == rejected);
    CHECK(names[0].on_foff == 0 && names[0].on_type == (S_SCT | S_MIN));
    CHECK(names[1].on_type == (S_EXT | S_ABS) && names[1].on_valu == UINT32_C(0x89abcdef));
    if (!rejected)
        CHECK(names[1].on_foff >= 0 && (uint32_t)names[1].on_foff == position);
}

int main(void)
{
    FILE* fp = fopen("fields.bin", "w+b");
    const lab_id ids[] = { 0, 255, 256, INT16_MAX };
    const offset offsets[] = { INT32_MIN, -65537, -32769, -1, 0, 32768, 65537, INT32_MAX };
    const struct ranlib entries[] = {
        { .ran_off = 0, .ran_pos = 65537 },
        { .ran_off = 32768, .ran_pos = INT32_MAX }
    };
    struct ranlib index[2];
    struct ar_hdr member = { .ar_name = "a", .ar_date = INT32_MIN, .ar_size = INT32_MAX };
    struct ar_hdr decoded;
    int c;

    CHECK(fp != NULL);
    CHECK(sr_word_increment(2, 1, 1, 15, true) == INT16_MIN);
    CHECK(sr_word_increment(2, -1, 3, 14, true) == 16384);
    CHECK(sr_word_increment(4, 1, 1, 31, true) == INT32_MIN);
    CHECK(sr_word_increment(4, -1, INT32_MIN, 1, true) == 0);
    CHECK(sr_word_increment(4, 1, 65537, 65537, false) == 131073);
    CHECK(sr_word_increment(4, -1, INT32_MIN, -1, false) == INT32_MIN);

    for (size_t i = 0; i < sizeof(ids) / sizeof(ids[0]); ++i)
        wr_int2(fp, ids[i]);
    for (size_t i = 0; i < sizeof(offsets) / sizeof(offsets[0]); ++i)
        wr_int4(fp, offsets[i]);
    memcpy(index, entries, sizeof(entries));  /* wr_ranlib packs in place. */
    wr_ranlib(fp, index, 2);
    wr_arhdr(fp, &member);

    rewind(fp);
    for (size_t i = 0; i < sizeof(ids) / sizeof(ids[0]); ++i)
        CHECK(rd_int2(fp) == ids[i]);
    for (size_t i = 0; i < sizeof(offsets) / sizeof(offsets[0]); ++i)
        CHECK(rd_int4(fp) == offsets[i]);
    rd_ranlib(fp, index, 2);
    for (int i = 0; i < 2; ++i) {
        CHECK(index[i].ran_pos == entries[i].ran_pos);
        CHECK(index[i].ran_off == entries[i].ran_off);
    }
    CHECK(rd_arhdr(fp, &decoded) == 1);
    CHECK(decoded.ar_date == member.ar_date && decoded.ar_size == member.ar_size);
    CHECK(errors == 0 && fgetc(fp) == EOF && !ferror(fp));

    printf("{\"bits_per_byte\":%d,\"int\":%zu,\"long\":%zu,\"pointer\":%zu,"
           "\"arith\":%zu,\"offset\":%zu,\"label\":%zu,\"label_unsigned\":%d,"
           "\"lab_id\":%zu,\"lab_id_signed\":%d,\"ranlib\":%zu,\"outname\":%zu,"
           "\"bytes\":\"", CHAR_BIT, sizeof(int), sizeof(long), sizeof(void*),
           sizeof(arith), sizeof(offset), sizeof(label), (label)-1 > 0,
           sizeof(lab_id), (lab_id)-1 < 0, sizeof(struct ranlib), sizeof(struct outname));
    rewind(fp);
    while ((c = fgetc(fp)) != EOF)
        printf("%02x", (unsigned)c);
    CHECK(!ferror(fp));

    /* The high word of a malformed size must sign-extend just like a date.
     * The archiver checks this decoded value before using it as a length. */
    CHECK(fseek(fp, -4, SEEK_END) == 0);
    CHECK(fwrite("\377\377\377\177", 1, 4, fp) == 4);
    CHECK(fseek(fp, -AR_TOTAL, SEEK_END) == 0);
    CHECK(rd_arhdr(fp, &decoded) == 1 && decoded.ar_size == -32769 && !errors);

    check_extent(fp, INT32_MAX - SZ_HEAD, 0);
    check_extent(fp, (uint32_t)INT32_MAX - SZ_HEAD + 1, LONG_MAX == INT32_MAX);
    check_extent(fp, UINT32_MAX, 1);
    check_name(fp, INT32_MAX);
    check_name(fp, UINT32_C(0x80000000));
    check_name(fp, UINT32_C(0x80010000));
    rd_close();
    puts("\"}");
    return 0;
}
