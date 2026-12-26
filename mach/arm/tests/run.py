#!/usr/bin/env python3
"""Platform check for the ARM backend: compile and run mach/arm/tests/*.

Every program in this directory is compiled with ACK for a Linux platform and
executed under a user-mode emulator (``qemu-arm`` when the producer is a
non-ARM host).  The expected output is the output the same source produces
for ``linux386``; identical here means the ARM code generator, the ARM
assembler, the runtime library and the Modula-2/Pascal front ends all agree
with the reference platform.

Usage:
    python3 mach/arm/tests/run.py --ack .obj/staging/bin/ack --runner qemu-arm
    python3 mach/arm/tests/run.py --ack .obj/staging/bin/ack --platform linux386

CI's target matrix can call this with the staging tree it built; without
``--runner`` (and on a host of the right architecture) the executables are run
directly.
"""

import argparse
import os
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent

# name, source, exact stdout expected (see NOTES-ARM.md, "M3"/"M4")
FUNCTIONS = """\
10 3210000004
1 2 3 4 100
5 2 2 0 8 10 10 8 2 2 4 6 10 10 8 14 14
916018959 -280401309
18 18
51 204 170
83998 120 29999999995
30 20 21 20
0 wrong
"""

TWO_WORDS = """\
101246293546359 253250 5736497253975174049 25705033259 1
-1 1 0 1
9841000088570 77
8 11 9 t
-65 -57
1803 263
"""

TABLES = """\
-784 -700 -616 -532 -448
-1764 -1512 -1260 -1008 -756
-2744 -2324 -1904 -1484 -1064
-3724 -3136 -2548 -1960 -1372
-4704 -3948 -3192 -2436 -1680
0 -129024 0
56564 -112896 6596
130376 -101808 16436
204188 -100800 26276
278000 -114912 36116
1380771360
"""

POINTERS = """\
9 0 35 0
-8 1 98 5
18 14 162 -3
12 1 225 -2
12
"""
REPEATED = """\
3 74565 100000 0 0 0 100 0 0
4 74565 100000 0 0 1 100 164 0
5 74565 100000 0 0 2 100 328 77
6 74565 100000 0 0 3 100 492 77
8 74565 100000 0 0 5 550 656 77
9 74565 100000 0 0 6 500 820 77
10 74565 100000 0 0 7 550 984 77
12 74565 100000 0 0 9 550 1148 77
"""
HOISTED = """\
-74983
-75041
-75083
-75 9 75 -39 87 0 82 1 
"""
SAVEORDER = """\
0 -45 273 619 4011 50380 600012
1 3093 1036 1438 4025 51287 600035
2 9235 2270 2728 4033 52698 600061
"""
COUNTDOWN = """\
0:-1 0:-1 1:-1 1:-1 1:-1 2:-1 0:-1 0:-1 3 6
1:-1 1:-1 2:-1 2:0 2:0 1:0 1:-1 1:-1 3 5
2:-1 2:-1 3:-1 2:1 2:1 1:1 3:-1 2:-1 2 5
7:-1 7:-1 8:-1 2:6 2:6 1:6 28:-1 7:-1 1 5
10:2 10:2 10:3 2:11 2:11 1:11 57:13 10:2 1 5
10:-11 0:-2 10:-10 2:-2 1:-2 2:-2 0:-3 10:-11 3 8
10:-15 0:-6 10:-14 2:-6 1:-6 2:-6 0:-11 10:-15 3 8
10:2147483638 0:2147483647 10:2147483639 2:2147483647 1:2147483647 2:2147483647 0:-1 10:2147483638 3 7
10:2147483639 0:-2147483648 10:2147483640 2:-2147483648 1:-2147483648 2:-2147483648 0:1 10:2147483639 3 7
10:2147483637 10:2147483637 10:2147483638 2:2147483646 2:2147483646 1:2147483646 2147483647:-3 10:2147483637 1 5
.0.01234........... 4
14 -21 -42 2 15
"""
PARKED = """\
0 -93240 908 -272 0 477 0 2
1 10748 -16 6 0 -18 2 4
3 315573 -7758 443354 0 -455 -6 6
17 0 -54 -65438 2047 -801 30 8
42 4892 1936 -87318 0 -740 182 10
81 48948 -280 4928 0 -37 -382 12
104 339791 3642 2114 5756 -784 82 14
246 356906 -13132 14598 6867 -788 544 16
"""

COUNTS = """\
3280 9841 42646 508477 2627680 0
0 1 94 1305 6832 0
0 1 33 566 2977 0
0 17 102 1181 6288 0
5 6 11 82 405 0
0 1 6 77 400 0
0 2 10 82 400 0
0 2 10 82 400 0
0 8 16 88 400 0
1636 8197 41002 506833 2626036 0
3288 9848 14221 6280 10815 0
3280 9841 14215 6277 10813 0
23 19 20 30 27 0
39 40 45 119 439 0
0 29 82 201 544 24
54 55 60 131 454 24
255 31 252 124 0
511 63 316 188 1
1791 223 636 508 6
19967 2495 5180 5052 244
102655 12831 25852 25724 1296
cbf43926 0
"""

AGAIN = """\
 0 1211 0 -97 2122 97 -97 2122 97 -97 2122 97 -97 2122 97 56 2222 -56 -120 2122 120 -9 2122 9 -98 2122 98
3 0 0 0
 97 2222 97000 0 1211 97 -98 1211 97 -98 1211 97 -98 1211 97 153 2222 96944 -23 2122 97120 88 2222 97009 -1 2122 97098
3 197 97 1
 97 2222 97000 98 1211 97 0 1211 97 -1 1211 97 155 1211 97 153 2222 96944 -23 2122 97120 88 2222 97009 -1 2122 97098
3 197 97 6
 97 2222 97000 98 1211 97 1 1211 97 0 1211 97 156 1211 97 153 2222 96944 -23 2122 97120 88 2222 97009 -1 2122 97098
3 197 97 6
 97 2222 97000 98 1211 97 -155 1211 97 -156 1211 97 0 1211 97 153 2222 96944 -23 2122 97120 88 2222 97009 -1 2122 97098
3 197 97 6
 -56 2122 -56000 -153 2122 -55903 -153 2122 -55903 -153 2122 -55903 -153 2122 -55903 0 1221 -56 -176 2122 -55880 -65 2122 -55991 -154 2122 -55902
2 -56 -56 1
 120 2222 120000 23 2222 120097 23 2222 120097 23 2222 120097 23 2222 120097 176 2222 119944 0 1211 120 111 2222 120009 22 2222 120098
1 220 120 1
 9 2222 9000 -88 2122 9097 -88 2122 9097 -88 2122 9097 -88 2122 9097 65 2222 8944 -111 2122 9120 0 1211 9 -89 2122 9098
3 109 421 10
 98 2222 98000 1 2222 98097 1 2222 98097 1 2222 98097 1 2222 98097 154 2222 97944 -22 2122 98120 89 2222 98009 0 1211 98
3 198 98 1
21 22 22 22 12 7 5 -1 1 7 0
22 21 22 22 22 15 -3 2 5 9 9
12 12 11 12 22 -9 4 -4 -3 9 9
22 22 22 21 22 12 11 3 4 9 9
22 22 22 22 21 33 0 11 11 9 9
3 -9 -10 -1 -1 0
"""

LASTSTEP = """\
10: 1000 500 250 125 62 31 15 7 3 1 0 0
0: 0 46 45 44 43 42 41 40 64 81 100 121
14: 0 1 4 9 9 25 36 49 64 81 100 121
9: 1 4 9 16 25 36 49 64 81 81 100 121
10: 4 -4 3 -3 2 -2 1 -1 0 0 100 121
530570: 0 1 4 9 16 25 36 49 64 81 100 121
5 91507
91xy!
"""
GLOBALS = """\
42021 dc1b77ae:bf34dad 45 54 765 715 123 -131066 51 -218747377 2
6e08c90b 64f0eeb9:26e6076 82 151 765 735 123 -60954 55 602777407 6
41d1ae74 7b07ce91:e5906136 363 240 765 735 123 -253242 61 -1078950400 10
d47ca0f6 305f050c:368dcc74 432 217 765 735 123 -183130 69 -864084971 14
c3750cf8 2ceb16e0:a1c54aec 397 718 765 735 123 -375418 79 -41551119 18
8e:a0 52 30 4
"""
PAIRS = """\
0:80000000 0:80000000 2:fffffffd 0:0 125b2:800fee08 0:0 0:0 80000000
0:1 ffffffff:ffffffff 1:0 0:0 ffffffff:0 0:80000000 0:0 0:0 ffffffff:ffffffff 80000000:0 0 0 1 0 1 0
0:ffffffff 0:1 5:fffffff6 0:1 46ae7:229fe5 0:0 ffffffff:ffffffff ffffffff
0:2 0:0 1:1 0:0 ffffffff:1 0:80000001 1234567:89abcdef 0:1 ffffffff:ffffffff 80000000:0 0 0 1 0 1 0
fffffff9:fffffffc 0:1 3:fffffffe 20807ff:fffffffc 24f41:f1408 1:fffffffb 0:1 1
0:0 ffffffff:fffffffe 0:ffffffff ffffffff:0 ffffffff:ffffffff ffffffff:7fffffff fedcba98:76543211 7fffffff:80000001 ffffffff:ffffffff 80000000:0 1 0 1 0 0 1
ffffffff:fffffffe 0:80000000 fffffff5:7ffffffd 0:83060400 fffbda03:fee08 0:0 ffffffff:80000000 ffffffff
0:80000001 0:7fffffff 1:80000000 0:0 ffffffff:80000000 0:0 c4d5e6f7:80000000 0:80000000 ffffffff:ffffffff 80000000:0 0 0 1 1 0 0
b7119350:480e32db 0:f 6cd97a4:26c54304 1:60c07fc 1cdf1a7d:4425b87d 0:0 ffffffff:1 88888888
1:0 0:fffffffe 1:ffffffff 0:0 ffffffff:ffffffff 0:7fffffff 88888887:76543211 0:80000001 ffffffff:ffffffff 80000000:0 0 0 1 0 0 0
fffffc9a:0 1:0 a:fffffffd 1:60c0800 e7704:fee08 0:0 ffffffff:0 0
1:1 0:ffffffff 2:0 1:0 ffffffff:0 1:80000000 89abcdef:0 1:0 ffffffff:ffffffff 80000000:0 0 1 1 0 0 0
ffffcb39:ffffe27a 0:1 1:3 20807fe:f9f3f800 fff4cc90:346cc7 1:fffffffb 1:0 1
ffffffff:1 fffffffe:ffffffff 0:0 ffffffff:0 ffffffff:0 ffffffff:80000000 76543211:0 7fffffff:0 ffffffff:ffffffff 80000000:0 1 0 0 0 0 0
ffffffff:ffffd1a7 0:f a437967:ea4bcdf4 12a26b8:51eb851c eb507b37:3bc3d0cd 0:1b4e819 fedcba98:76543211 0
1234567:89abcdf0 1234567:89abcdee 1234568:89abcdef 1234567:0 ffffffff:89abcdef 1234567:9abcdef dca5e208:90f2a521 1234567:80000001 ffffffff:ffffffff 80000000:0 0 1 1 0 0 0
"""
TAILS = """\
-3 1 15 0 0 0 48
-2 1 57 0 0 -1294967296 1374
-1 11 93 5 1 1705032704 30576
0 13 75 7 2 -884901888 47028
1 23 13 10 3 2115098112 24042
3 25 16 15 4 820130816 4580
5 35 32 20 -5 -820130816 11522209
7 37 55 26 -5 474836480 12662883
"""
LEFTOVER = """\
6501 12 13642 335
6511 123 1034744 548
6521 234 2055846 761
6531 345 3076948 974
6531
"""
RANGES = """\
186315 969729 206797 119388 826292 -156153 -953818 -522603 -129124 -659489 
165223893 152622300 149404872 -181453881 -181722000 -8249007 -8517126 -8249100 -1 0 1 2 3 4 5 6 7 8 9 -1 -1 -1 -1 -1 -1 -1 10 11 12 13 14 15 -1 -1 309039 58 25344
"""
CONDITIONS = """\
100/1/1/0/5 100/0/0/2/5 100/0/1/0/5 1000/0/0/3/5 0/0/1/0/0 1000/0/0/3/5 0/0/1/0/0 3
100/0/1/0/5 100/1/1/1/5 100/0/1/0/5 1000/0/0/3/5 0/0/1/0/0 1000/0/0/3/5 0/0/1/0/0 3
100/0/0/2/5 100/0/0/2/5 100/1/1/0/5 1000/0/0/3/5 0/0/1/0/0 1000/0/0/3/5 0/0/1/0/0 4
1/0/1/0/0 1/0/1/1/0 1/0/1/0/0 100/1/1/1/5 0/0/1/0/0 1000/0/0/3/5 0/0/1/0/0 7
1011/0/0/2/5 1011/0/0/2/5 1011/0/0/2/5 1011/0/0/3/5 110/1/1/0/5 1011/0/0/3/5 11/0/1/0/0 8
1/0/1/0/0 1/0/1/1/0 1/0/1/0/0 1/0/1/1/0 0/0/1/0/0 100/1/1/1/5 0/0/1/0/0 11
1011/0/0/2/5 1011/0/0/2/5 1011/0/0/2/5 1011/0/0/3/5 1010/0/0/2/5 1011/0/0/3/5 110/1/1/0/5 12
10
"""
ADDRESSES = """\
302 8617 1915 6 0 0
312 7892 5531 562 12 1
322 7167 6169 1118 108 5
332 6442 6122 1674 228 18
342 5717 6302 2226 372 58
26101 0 67
"""
REMAINDER = """\
-2147153862 d75f3e21 -529100521
2147287218 76281cf7 1763668371
2147287218 b0d7f50 1227133539
2147287218 aba53a62 1227133500
2147287218 39f8eb6c -1227133410
2147287222 f964c1fe 93520
2147287218 3108a8a7 93556
2147287230 17ba2502 1426
2147287218 1f27577c -444
2147287218 32cf1d05 308
2147287204 373acccc 282
2147287212 59ba7079 152
2147287294 3f362bb0 -144
2147287218 db070747 -76
2147287268 c561e0e2 98
2147287268 c50f7654 21
2147287148 97810d70 19
2147287220 21d0645 -28
2147287218 259f2a2c -55
2147287218 ba3b2b83 -47
2147288924 cef200ed 1022
2147286860 85a2b9e7 4
2147287218 731a4091 65279
-2147287220 5a34d902 -198
-2147287220 289d53ea 79
2147287218 17b5e01 -2147483213
2147287214 31f9720a 20
2147287214 e32d4749 -18
0 0 -9737348 40
1 1 1603174587 47
4294967295 -1 1518577724 57
2 2 -21474810 62
4294967294 -2 -21474870 74
3 3 253652 77
4 4 337870 84
7 7 18 89
8 8 619702095 96
4294967288 -8 -607430767 120
9 9 676 111
10 10 427 118
24 24 1846835721 112
59 59 325 85
60 100 414 92
4294967236 -100 -49 220
100 140 103 164
255 415 689 91
256 416 822 96
4294967040 -416 -427 216
1000 1640 5201 40
65535 181215 48735 -9652
65536 181216 106237 -10300
2147483647 31407 -1590452668 -150323675
2147483649 -31407 -1558897818 -150323573
2147483648 -31408 -1458974105 -171798400
1234567890 233130 -1535966191 -222222046
3060399406 -233130 1555470292 -222221858
-1 688
"""
WIDE = """\
0 3407b1a8 6925fe14 236
88ce7425 10f0ff0d 7365d232 218
ba4e2152 ec128817 33b8947 2005
66a812ed 277ab03b a029794d 218
b632980c d4183b2c 4aa469b7 218
198c29dc d2064b70 c352eac9 154
9a0493c2 3d16524d a1065e03 154
2cc4db6a bcfa5941 fbdd80de 666
13cc3621 1d448a0f 4c9ec405 666
feaa0781 3324b39a c99b8da3 -853
8ef60a22 f577063a 82932dc1 -853
96eb05a0 a16f54e2 a19848c1 666
caae467b d11d24a0 3cbfaab -853
ad04a451 339be0a3 cd92a9b3 666
776181b9 d7d10884 192e5e38 -853
ddd33b94 4486b3cc a37931e7 666
77174466 ffe6a94c 5327cc2b 666
"""
STEPS = """\
ahovcjqxelszgnubipwdkryfmtahov axurolifczw 30 0
217 -1 1045849
5 108 9
209 211 1
-75 29021 54 -26138 -73 -18065 56 -7688 -71 385 58 10762 -69 18835 60 29212 -67 -28251 
"""
HELPERS = """\
-15 -1 ef4b54c5 4e15ad69 43 0 60 104
-16 2 4bfd832e 6194c51d 103 0 60 109
-17 9 26809d11 87ac558e 163 0 60 121
-18 20 79c478e7 fbd35da3 223 0 60 143
-19 35 84bd9783 c1a1827a 283 0 60 178
"""
KNOWN = """\
0 0 7fffffff ffffffff ffffffff ffffffff 12345677 10000ff 12 0 -1 3 -1 -1 -1 3 -1 -1
0 0 7fffffff fffffffe 0 2 12345677 1000100 0 2 0 3 -1 -1 -1 3 -1 -1
0 9 0 0 ffffffff fffffffc 12345677 10000fe 10 -2 -2 0 -2 -2 -2 2 -2 -2
0 13 7fffffff fffffff5 0 1d 12345677 1000109 9 2 2 3 0 2 -1 3 -1 -1
0 9 7fffffff fffffff6 0 1a 12345677 1000108 8 2 2 3 -1 0 -1 3 -1 -1
0 ffffffff 7ffffffe ffffffff 2 ffffffff 12345678 10000ff 9 2 2 3 2 2 0 3 -1 2
ffffffff a 0 ffffffff fffffffc ffffffff 12345676 10000ff 10 -2 -2 -1 -2 -2 -2 0 -2 -2
80000000 8 0 0 7fffffff fffffffc 92345677 10000fe 9 2 2 3 2 2 2 3 0 2
0 ffffffff 7fffffff 0 2 fffffffc 12345678 10000fe 9 2 2 3 2 2 -1 3 -1 0
9 9 6 0
249 69612 256
0 157720494 9 187109426 10 216483766 15 -69425350 -1 -40051010 -1 -10676670 
"""
SWITCHES = """\
1648 1672 0
31 30 49 560 20 20 30 27 23 
180 179 199 3717 21 21 179 176 172 
-2979 -2978 -2955 -65472 22 22 -2968 -2969 -2971 
-39999 -40000 -40024 920046 -23 -23 -40000 -40003 -40007 
1 1 25 24 24 24 6 4 1 
8 7 31 125 25 25 7 4 0 
8 97 27
13 4 2 12 4 4
"""

PROGRAMS = [
    ("hello42", "hello42.c", "hello, world: 42\n"),
    ("hello48", "hello48.c", "hello, world: 48\n"),
    ("fib", "fib.c",
     "fib(0)=0\nfib(1)=1\nfib(2)=1\nfib(3)=2\nfib(4)=3\n"
     "fib(5)=5\nfib(6)=8\nfib(7)=13\nfib(8)=21\nfib(9)=34\n"),
    ("arrays", "arrays.c",
     "static sum=31\nlocal[4]=16\nlocal[3]=9\nlocal[2]=4\nlocal[1]=1\n"
     "local[0]=0\ntotal=47\n"),
    ("printf", "printf.c",
     "dec=1234 neg=-1234 uns=3456789012 hex=beef HEX=BEEF oct=755\n"
     "char=Z str=ack width=[   42] left=[42   ] zero=[00042]\n"
     "percent=% done\n"),
    ("exact64-stdio", "exact64-stdio.c", "exact64 integer stdio ok\n"),
    ("floats", "floats.c", ""),
    ("nan-order", "nan-order.c", ""),
    ("structs", "structs.c",
     "p=(3,4)\nrect area 50\nrs areas 2 and 6\ntagged A: 72\n"
     "big sum 21, v[5] 6\nnested 10\n"),
    ("hellop", "hello.p", "hello from Pascal: 42\n"),
    ("hello-m2", "hello.mod", "hello from Modula-2: 42\n"),
    ("m2openarray", "m2openarray.mod", "hi\n"),
    ("exact64-division", "exact64-division.c", "exact64 division and remainder ok\n"),
    ("exact64-conversions-switch", "exact64-conversions-switch.c",
     "exact64 narrow conversions and switches ok\n"),
    ("pointer-steps", "pointer-steps.c",
     "302 23 8 302\n"
     "2 1 0 2 1 0\n"
     "2 6\n"
     "2 6\n"
     "77 3 78 3\n"
     "-12 -2147483648 1073741824 -3 3 1 -1\n"
     "-42 -49 -70 -45\n"
     "2302 6 697 133822688\n"),
    ("offsets", "offsets.c",
     "254 0 0 499\n"
     "1 13 6\n"
     "2147483649 -18 4173777630\n"
     "80000001 70000000\n"
     "7fffffff 0\n"
     "78157ed6 fffbac2c\n"
     "100005 -99995 214988\n"
     "100000 5902 4095\n"
     "24 132 7\n"
     "318 -3105 1861152487\n"
     "212 -2160 1861152488\n"
     "106 -1215 1861152497\n"
     "0 -270 1861152497\n"
     "0 675 6\n"
     "-106 1620 7\n"
     "-212 2565 16\n"),
    ("halfwords", "halfwords.c",
     "64380 140257 47063\n27980 -87614 90086 -62829\n55 620718329\n"),
    ("literal-pools", "literal-pools.c", "0 wrong\n"),
    ("division", "division.c", "155 values, 0 wrong\n"),
    ("large-first", "large-first.c", "100001 -99998 123456795 400014 5 3\n0 1000000 -199983\n"),
    ("wide-constants", "wide-constants.c",
     "-32777 441609 -75205\n-116222 400013766\n"),
    ("functions", "functions.c", FUNCTIONS),
    ("two-words", "two-words.c", TWO_WORDS),
    ("helper-register", "helper-register.c",
     "0 -209975378\n"
     "1 77125080\n"
     "2 892781549\n"
     "3 -1030390505\n"
     "80 97 118 145\n"
     "0 5\n"),
    ("list-order", "list-order.c",
     "ffffffff cfd07000\n"
     "fffffff6 afd07000\n"
     "1 2 -69277 95075258 5\n"),
    ("tables", "tables.c", TABLES),
    ("switches", "switches.c", SWITCHES),
    ("known", "known.c", KNOWN),
    ("helpers", "helpers.c", HELPERS),
    ("steps", "steps.c", STEPS),
    ("wide", "wide.c", WIDE),
    ("remainder", "remainder.c", REMAINDER),
    ("addresses", "addresses.c", ADDRESSES),
    ("conditions", "conditions.c", CONDITIONS),
    ("ranges", "ranges.c", RANGES),
    ("leftover", "leftover.c", LEFTOVER),
    ("hoisted", "hoisted.c", HOISTED),
    ("saveorder", "saveorder.c", SAVEORDER),
    ("tails", "tails.c", TAILS),
    ("repeated", "repeated.c", REPEATED),
    ("pointers", "pointers.c", POINTERS),
    ("pairs", "pairs.c", PAIRS),
    ("globals", "globals.c", GLOBALS),
    ("countdown", "countdown.c", COUNTDOWN),
    ("parked", "parked.c", PARKED),
    ("counts", "counts.c", COUNTS),
    ("again", "again.c", AGAIN),
    ("laststep", "laststep.c", LASTSTEP),
    ("capital", "capital.c", "9 15 4\n"),
    ("args", "args.c", "ok\n"),
    ("signals", "signals.c", "signals ok\n"),
    ("longjmp", "longjmp.c", "10 13 16 19 250 1\n"),
    ("stale", "stale.c",
     "9 8\n"
     "8 9\n"
     "0 3\n"
     "2 2\n"
     "1 1\n"
     "0 0\n"
     "7 6\n"
     "6 7\n"
     "32767 50\n"),
    ("aliases", "aliases.c",
     "-1 65535 65535 -1 65535\n"
     "65535 32768 65535 65535 65535\n"
     "32768 1 1 32768 32768\n"),
    ("overlap", "overlap.c",
     "10 10 -13 4 7 4\n"
     "10 10 -13 200 7 200\n"),
    ("square", "square.c",
     "25 25 31\n"
     "1 1 7\n"
     "0 0 6\n"
     "1 1 7\n"
     "0 0 6\n"
     "25 25 31\n"
     "1 1 7\n"
     "25 25 31\n"
     "1 1 7\n"),
    ("stale8", "stale8.c",
     "5005\n"
     "200200\n"
     "0 1\n"
     "0 2\n"
     "0 65529\n"
     "-1 4294967295\n"
     "1 0\n"
     "0 4\n"
     "-1 2147483648\n"
     "-1 2147483648\n"),
    ("convert8", "convert8.c",
     " +0000000000000000 +0000000000000000 +0000000000000000 +0000000000000000 0000000000000000 0000000000000000\n"
     " +0000000000000001 +0000000000000001 +0000000000000000 +0000000000000000 0000000000000001 0000000000000001\n"
     " -0000000000000001 -0000000000000001 +8000000000000000 +8000000000000000 ffffffffffffffff ffffffffffffffff\n"
     " +0000000000000005 +0000000000000005 +0000000000000002 +0000000000000002 0000000000000005 0000000000000005\n"
     " -0000000000000007 -0000000000000007 +8000000000000000 +8000000000000000 fffffffffffffff9 fffffffffffffff9\n"
     " +00000000b2d05e00 +00000000b2d05e00 +0000000059682f00 +0000000059682f00 00000000b2d05e00 00000000b2d05e00\n"
     " -00000000b2d05e00 -00000000b2d05e00 +7fffffffa697d000 +8000000000000000 ffffffff4d2fa200 ffffffff4d2fa200\n"
     " +0000000001000001 +0000000001000000 +0000000000800000 +0000000000800000 0000000001000001 0000000001000000\n"
     " -0000000001000001 -0000000001000000 +7fffffffff800000 +8000000000000000 fffffffffeffffff ffffffffff000000\n"
     " +0000000002000003 +0000000002000004 +0000000001000001 +0000000001000000 0000000002000003 0000000002000004\n"
     " +8000000000000000 +8000000000000000 +4000000000000000 +4000000000000000\n"
     " -8000000000000000 -8000000000000000 +4000000000000000 +4000000000000000 8000000000000000 8000000000000000\n"
     " +0020000000000000 +0020000000000000 +0010000000000000 +0010000000000000 0020000000000000 0020000000000000\n"
     " -0020000000000004 -0020000000000000 +7ff0000000000000 +7ff0000000000000 ffdffffffffffffc ffe0000000000000\n"
     " +0123456789abcdf0 +0123456800000000 +0091a2b3c4d5e6f8 +0091a2b400000000 0123456789abcdf0 0123456800000000\n"
     " +4000004000000000 +4000008000000000 +2000002000000000 +2000000000000000 4000004000000000 4000008000000000\n"
     " +4000004000000000 +4000000000000000 +2000002000000000 +2000000000000000 4000004000000000 4000000000000000\n"
     " -4000004000000000 -4000008000000000 +5fffffe000000000 +6000000000000000 bfffffc000000000 bfffff8000000000\n"
     " +0000000100000000 +0000000100000000 +0000000080000000 +0000000080000000 0000000100000000 0000000100000000\n"
     " -0000000100000000 -0000000100000000 +7fffffff80000000 +8000000000000000 ffffffff00000000 ffffffff00000000\n"
     " 0000000000000000 0000000000000000\n"
     " 0000000000000000 0000000000000000\n"
     " 0000000000000001 0000000000000001\n"
     " ffffffffffffffff ffffffffffffffff\n"
     " 0000000080000000 0000000080000000\n"
     " ffffffff7fffffff ffffffff80000000\n"
     " 00000000ffffffff 0000000100000000\n"
     " fffffffeffffffff ffffffff00000000\n"
     " 00038d7ea4c68000 00038d7ea4000000\n"
     " fffc72815b398000 fffc72815c000000\n"
     " 7facf7419d980000 7facf78000000000\n"
     " 805308be62680000 8053088000000000\n"),
    ("widen", "widen.c",
     "0000000000000006 1 1\n"
     "0000000000000007 1 1\n"
     "fffffffffffffff6 2 0\n"
     "ffffffffffffffee 0 3\n"
     "ffffffffffffffd6 2 2\n"
     "fffffffffffffffb 2 0\n"
     "fffffffffffffffb 1 0\n"
     "ffffffffffffffff 2 2\n"
     "fffffffb1c4d6e00 1 1\n"
     "0000000000000010 0 0\n"),
    ("wrapped", "wrapped.c",
     "0000 f011 f011 f011 ff10 0f00 0f00 f011 01\n"
     "0001 0001 f011 ff10 ff10 ff10 0000 f011 f0\n"
     "0001 0001 0001 ff10 ff10 ff10 0001 f011 f0\n"
     "0001 0f00 0f00 0f00 ff10 f010 f011 0f00 f0\n"
     "ff10 0f00 0f00 0f00 0000 f011 f011 0f00 f0\n"
     "ff10 ff10 0f00 0000 0001 0001 ff10 0f00 01\n"
     "ff10 f010 f011 f011 0001 0f00 0f00 f011 01\n"
     "0001 0001 0001 ff10 ff10 ff10 0001 0f00 f0\n"),
    ("dropped", "dropped.c",
     "1 2 0 10\n-3 70 0 10\n5 7 0 6\n"),
    ("pushes", "pushes.c",
     "209096712 -6288 1234 44\n"
     "20075874 18\n"
     "1 two 3 4 five 9\n"),
    ("multiply8", "multiply8.c",
     "signed 37d19e41b6defe4f\n"
     "unsigned f25ce7c4478c9f30\n"
     "mixed da727d7fad7cc88c\n"
     "half f84a7172257e3fc1\n"
     "full 96d4b329d76f0c19\n"
     "add 1c8f8b031999fe86\n"
     "high 316c51a62c422cbe\n"
     "deep 22b4228c02cb08e9\n"
     "constants d90244695b9cb751\n"
     "again 1efbd72b68486f67\n"
     "sums 19df09b8a9b8e406\n"),
    ("long-function", "long-function.c",
     "180df8b2 72d8d73b b98b9edb 7d46d0c5 a31ff687 571971ef 4fce 6408\n"),
    ("calls", "calls.c",
     "5 610 13 4\n6 5 11 0\n45 9999300000\n18 -18 42\n72 -5 20\n306 0\n"
     "11 22 33 44 55 66\n"),
]


def run(command, env, cwd, timeout=120):
    command = [str(c) for c in command]
    print("+ " + shlex.join(command), flush=True)
    return subprocess.run(command, env=env, cwd=cwd, stdin=subprocess.DEVNULL,
                          capture_output=True, text=True, timeout=timeout)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ack", type=Path, required=True, help="the built ack driver")
    ap.add_argument("--platform", default="linuxarm")
    ap.add_argument("--runner", default="qemu-arm",
                    help="emulator prefix for the executables (empty = run natively)")
    ap.add_argument("--output", type=Path, default=ROOT / ".obj/arm-tests")
    ap.add_argument("--only", help="comma separated program names")
    ap.add_argument("--skip", help="comma separated programs to leave out")
    ap.add_argument("--no-long-long", action="store_true",
                    help="leave out the programs that need long long")
    ap.add_argument("--flag", action="append", default=[],
                    help="one more option for the compiler, as --flag=-fsomething")
    args = ap.parse_args()

    ack = args.ack.resolve()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, ACKDIR=str(ack.parent.parent))
    runner = shlex.split(args.runner)
    only = set(args.only.split(",")) if args.only else None
    skip = set(args.skip.split(",")) if args.skip else set()
    unknown = (skip | (only or set())) - {name for name, _, _ in PROGRAMS}
    if unknown:
        ap.error("no such program: " + ", ".join(sorted(unknown)))
    if args.no_long_long:
        skip |= {name for name, source, _ in PROGRAMS
                 if "long long" in (HERE / source).read_text()}

    failures = 0
    # -O4 adds the global optimizer.
    programs = [(name + level, level, source, expected)
                for name, source, expected in PROGRAMS
                if name not in skip and (not only or name in only)
                for level in ("-O", "-O4")]
    if not programs:
        ap.error("no tests selected after applying platform and program filters")
    for name, level, source, expected in programs:
        src = HERE / source
        exe = output / (name + ".exe")
        exe.unlink(missing_ok=True)
        compiled = run([ack, "-m" + args.platform, level, *args.flag, "-o", exe, src],
                       env, output)
        if compiled.returncode != 0:
            failures += 1
            print("FAIL %s: compile failed\n%s" % (name, compiled.stderr))
            continue
        if runner:
            executed = run(runner + [exe], env, output)
        else:
            executed = run([exe], env, output)
        ok = executed.returncode == 0 and executed.stdout == expected
        if ok:
            print("ok   %s (%d bytes)" % (name, exe.stat().st_size))
        else:
            failures += 1
            print("FAIL %s: exit=%s" % (name, executed.returncode))
            if executed.stdout != expected:
                print("  expected:\n    " + expected.replace("\n", "\n    "))
                print("  actual:\n    " + executed.stdout.replace("\n", "\n    "))
            if executed.stderr:
                print("  stderr:\n    " + executed.stderr.replace("\n", "\n    "))
    if failures:
        print("\n%d of %d test(s) failed on %s"
              % (failures, len(programs), args.platform))
        return 1
    print("\nall %d test(s) passed on %s" % (len(programs), args.platform))
    return 0


if __name__ == "__main__":
    sys.exit(main())