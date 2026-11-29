/*
 * inttypes.h - integer format macros and greatest-width integer functions
 */

#ifndef _INTTYPES_H
#define _INTTYPES_H

#include <stdint.h>

#define PRId8   "d"
#define PRIi8   "i"
#define PRIo8   "o"
#define PRIu8   "u"
#define PRIx8   "x"
#define PRIX8   "X"

#define PRId16  "d"
#define PRIi16  "i"
#define PRIo16  "o"
#define PRIu16  "u"
#define PRIx16  "x"
#define PRIX16  "X"

#if _EM_WSIZE == 4
#define PRId32  "d"
#define PRIi32  "i"
#define PRIo32  "o"
#define PRIu32  "u"
#define PRIx32  "x"
#define PRIX32  "X"
#else
#define PRId32  "ld"
#define PRIi32  "li"
#define PRIo32  "lo"
#define PRIu32  "lu"
#define PRIx32  "lx"
#define PRIX32  "lX"
#endif

#if _EM_LSIZE == 8
#define PRId64  "ld"
#define PRIi64  "li"
#define PRIo64  "lo"
#define PRIu64  "lu"
#define PRIx64  "lx"
#define PRIX64  "lX"
#elif _EM_LLSIZE == 8
#define PRId64  "lld"
#define PRIi64  "lli"
#define PRIo64  "llo"
#define PRIu64  "llu"
#define PRIx64  "llx"
#define PRIX64  "llX"
#endif

#define PRIdLEAST8  PRId8
#define PRIiLEAST8  PRIi8
#define PRIoLEAST8  PRIo8
#define PRIuLEAST8  PRIu8
#define PRIxLEAST8  PRIx8
#define PRIXLEAST8  PRIX8
#define PRIdLEAST16 PRId16
#define PRIiLEAST16 PRIi16
#define PRIoLEAST16 PRIo16
#define PRIuLEAST16 PRIu16
#define PRIxLEAST16 PRIx16
#define PRIXLEAST16 PRIX16
#define PRIdLEAST32 PRId32
#define PRIiLEAST32 PRIi32
#define PRIoLEAST32 PRIo32
#define PRIuLEAST32 PRIu32
#define PRIxLEAST32 PRIx32
#define PRIXLEAST32 PRIX32

#define PRIdFAST8   PRId8
#define PRIiFAST8   PRIi8
#define PRIoFAST8   PRIo8
#define PRIuFAST8   PRIu8
#define PRIxFAST8   PRIx8
#define PRIXFAST8   PRIX8
#define PRIdFAST16  PRId16
#define PRIiFAST16  PRIi16
#define PRIoFAST16  PRIo16
#define PRIuFAST16  PRIu16
#define PRIxFAST16  PRIx16
#define PRIXFAST16  PRIX16
#define PRIdFAST32  PRId32
#define PRIiFAST32  PRIi32
#define PRIoFAST32  PRIo32
#define PRIuFAST32  PRIu32
#define PRIxFAST32  PRIx32
#define PRIXFAST32  PRIX32

#if _EM_LSIZE == 8 || _EM_LLSIZE == 8
#define PRIdLEAST64 PRId64
#define PRIiLEAST64 PRIi64
#define PRIoLEAST64 PRIo64
#define PRIuLEAST64 PRIu64
#define PRIxLEAST64 PRIx64
#define PRIXLEAST64 PRIX64
#define PRIdFAST64  PRId64
#define PRIiFAST64  PRIi64
#define PRIoFAST64  PRIo64
#define PRIuFAST64  PRIu64
#define PRIxFAST64  PRIx64
#define PRIXFAST64  PRIX64
#endif

#if _EM_LSIZE == 8 || _EM_LLSIZE == 8
#define PRIdMAX PRId64
#define PRIiMAX PRIi64
#define PRIoMAX PRIo64
#define PRIuMAX PRIu64
#define PRIxMAX PRIx64
#define PRIXMAX PRIX64
#else
#define PRIdMAX PRId32
#define PRIiMAX PRIi32
#define PRIoMAX PRIo32
#define PRIuMAX PRIu32
#define PRIxMAX PRIx32
#define PRIXMAX PRIX32
#endif

#if _EM_PSIZE == 2
#define PRIdPTR PRId16
#define PRIiPTR PRIi16
#define PRIoPTR PRIo16
#define PRIuPTR PRIu16
#define PRIxPTR PRIx16
#define PRIXPTR PRIX16
#else
#define PRIdPTR PRId32
#define PRIiPTR PRIi32
#define PRIoPTR PRIo32
#define PRIuPTR PRIu32
#define PRIxPTR PRIx32
#define PRIXPTR PRIX32
#endif

#define SCNd8   "hhd"
#define SCNi8   "hhi"
#define SCNo8   "hho"
#define SCNu8   "hhu"
#define SCNx8   "hhx"
#define SCNd16  "hd"
#define SCNi16  "hi"
#define SCNo16  "ho"
#define SCNu16  "hu"
#define SCNx16  "hx"
#if _EM_WSIZE == 4
#define SCNd32  "d"
#define SCNi32  "i"
#define SCNo32  "o"
#define SCNu32  "u"
#define SCNx32  "x"
#else
#define SCNd32  "ld"
#define SCNi32  "li"
#define SCNo32  "lo"
#define SCNu32  "lu"
#define SCNx32  "lx"
#endif
#if _EM_LSIZE == 8
#define SCNd64  "ld"
#define SCNi64  "li"
#define SCNo64  "lo"
#define SCNu64  "lu"
#define SCNx64  "lx"
#elif _EM_LLSIZE == 8
#define SCNd64  "lld"
#define SCNi64  "lli"
#define SCNo64  "llo"
#define SCNu64  "llu"
#define SCNx64  "llx"
#endif
#define SCNdLEAST8  SCNd8
#define SCNiLEAST8  SCNi8
#define SCNoLEAST8  SCNo8
#define SCNuLEAST8  SCNu8
#define SCNxLEAST8  SCNx8
#define SCNdLEAST16 SCNd16
#define SCNiLEAST16 SCNi16
#define SCNoLEAST16 SCNo16
#define SCNuLEAST16 SCNu16
#define SCNxLEAST16 SCNx16
#define SCNdLEAST32 SCNd32
#define SCNiLEAST32 SCNi32
#define SCNoLEAST32 SCNo32
#define SCNuLEAST32 SCNu32
#define SCNxLEAST32 SCNx32
#define SCNdFAST8   SCNd8
#define SCNiFAST8   SCNi8
#define SCNoFAST8   SCNo8
#define SCNuFAST8   SCNu8
#define SCNxFAST8   SCNx8
#define SCNdFAST16  SCNd16
#define SCNiFAST16  SCNi16
#define SCNoFAST16  SCNo16
#define SCNuFAST16  SCNu16
#define SCNxFAST16  SCNx16
#define SCNdFAST32  SCNd32
#define SCNiFAST32  SCNi32
#define SCNoFAST32  SCNo32
#define SCNuFAST32  SCNu32
#define SCNxFAST32  SCNx32
#if _EM_LSIZE == 8 || _EM_LLSIZE == 8
#define SCNdLEAST64 SCNd64
#define SCNiLEAST64 SCNi64
#define SCNoLEAST64 SCNo64
#define SCNuLEAST64 SCNu64
#define SCNxLEAST64 SCNx64
#define SCNdFAST64  SCNd64
#define SCNiFAST64  SCNi64
#define SCNoFAST64  SCNo64
#define SCNuFAST64  SCNu64
#define SCNxFAST64  SCNx64
#endif
#if _EM_LSIZE == 8 || _EM_LLSIZE == 8
#define SCNdMAX SCNd64
#define SCNiMAX SCNi64
#define SCNoMAX SCNo64
#define SCNuMAX SCNu64
#define SCNxMAX SCNx64
#else
#define SCNdMAX SCNd32
#define SCNiMAX SCNi32
#define SCNoMAX SCNo32
#define SCNuMAX SCNu32
#define SCNxMAX SCNx32
#endif
#if _EM_PSIZE == 2
#define SCNdPTR SCNd16
#define SCNiPTR SCNi16
#define SCNoPTR SCNo16
#define SCNuPTR SCNu16
#define SCNxPTR SCNx16
#else
#define SCNdPTR SCNd32
#define SCNiPTR SCNi32
#define SCNoPTR SCNo32
#define SCNuPTR SCNu32
#define SCNxPTR SCNx32
#endif

typedef struct {
	intmax_t quot;
	intmax_t rem;
} imaxdiv_t;

extern intmax_t imaxabs(intmax_t _j);
extern imaxdiv_t imaxdiv(intmax_t _numer, intmax_t _denom);
extern intmax_t strtoimax(const char *_nptr, char **_endptr, int _base);
extern uintmax_t strtoumax(const char *_nptr, char **_endptr, int _base);

#endif
