 mes 2,4,4
 exp $main
cws
 bss 48,0,0
cowargv
 bss 4,0,0
cowheap
 bss 262144,0,0
 pro $f7_print_char,64
 loc 1
 lae cws+40
 loc 1
 cal $write
 asp 12
 ret 0
 end 64
 pro $f11_print,64
8
 lae cws+32
 loi 4
 loi 1
 lae cws+36
 sti 1
 lae cws+36
 loi 1
 loc 0
 beq *13
 bra *14
13
 ret 0
14
10
 lae cws+36
 loi 1
 lae cws+40
 sti 1
 lpi $f7_print_char
 cai
 lae cws+32
 loi 4
 loc 1
 adu 4
 lae cws+32
 sti 4
 bra *8
9
 ret 0
 end 64
c01_s0000
 rom ': yes\012\000'
 pro $f23_yes,64
 lae c01_s0000
 lae cws+32
 sti 4
 lpi $f11_print
 cai
 ret 0
 end 64
c01_s0001
 rom ': no\012\000'
 pro $f24_no,64
 lae c01_s0001
 lae cws+32
 sti 4
 lpi $f11_print
 cai
 ret 0
 end 64
 pro $f25_divs32,64
 lae cws+32
 loi 4
 lae cws+36
 loi 4
 cal $cow_dvs4
 asp 8
 lfr 4
 lae cws+40
 sti 4
 lae cws+32
 loi 4
 lae cws+36
 loi 4
 cal $cow_rms4
 asp 8
 lfr 4
 lae cws+44
 sti 4
 ret 0
 end 64
 pro $f26_divs8,64
 lae cws+32
 loi 1
 lae cws+33
 loi 1
 loc 128
 xor 4
 loc 128
 sbi 4
 exg 4
 loc 128
 xor 4
 loc 128
 sbi 4
 exg 4
 dvi 4
 loc 255
 and 4
 lae cws+34
 sti 1
 lae cws+32
 loi 1
 lae cws+33
 loi 1
 loc 128
 xor 4
 loc 128
 sbi 4
 exg 4
 loc 128
 xor 4
 loc 128
 sbi 4
 exg 4
 rmi 4
 loc 255
 and 4
 lae cws+35
 sti 1
 ret 0
 end 64
 pro $f27_divs16,64
 lae cws+32
 loi 2
 lae cws+34
 loi 2
 loc 32768
 xor 4
 loc 32768
 sbi 4
 exg 4
 loc 32768
 xor 4
 loc 32768
 sbi 4
 exg 4
 dvi 4
 loc 65535
 and 4
 lae cws+36
 sti 2
 lae cws+32
 loi 2
 lae cws+34
 loi 2
 loc 32768
 xor 4
 loc 32768
 sbi 4
 exg 4
 loc 32768
 xor 4
 loc 32768
 sbi 4
 exg 4
 rmi 4
 loc 65535
 and 4
 lae cws+38
 sti 2
 ret 0
 end 64
 pro $f28_neg32,64
 lae cws+32
 loi 4
 loc 0
 exg 4
 sbu 4
 lae cws+36
 sti 4
 ret 0
 end 64
c01_s0002
 rom 'i32 min/-1\000'
c01_s0003
 rom 'i32 min%-1\000'
c01_s0004
 rom 'i32 -7/2\000'
c01_s0005
 rom 'i32 -7%2\000'
c01_s0006
 rom 'i32 7/-2\000'
c01_s0007
 rom 'i32 7%-2\000'
c01_s0008
 rom 'i32 -min\000'
c01_s0009
 rom 'i8 min/-1\000'
c01_s000a
 rom 'i8 min%-1\000'
c01_s000b
 rom 'i16 min/-1\000'
c01_s000c
 rom 'i16 min%-1\000'
 pro $f2___main,64
 lae cowheap
 ste cws+0
 lae cowheap
 adp 262144
 ste cws+4
 loc -2147483648
 lae cws+32
 sti 4
 loc -1
 lae cws+36
 sti 4
 lpi $f25_divs32
 cai
 lae cws+44
 loi 4
 lae cws+12
 sti 4
 lae cws+40
 loi 4
 lae cws+8
 sti 4
 lae c01_s0002
 lae cws+32
 sti 4
 lpi $f11_print
 cai
 lae cws+8
 loi 4
 loc -2147483648
 beq *89
 bra *90
89
 lpi $f23_yes
 cai
 bra *86
90
 lpi $f24_no
 cai
86
 lae c01_s0003
 lae cws+32
 sti 4
 lpi $f11_print
 cai
 lae cws+12
 loi 4
 loc 0
 beq *94
 bra *95
94
 lpi $f23_yes
 cai
 bra *91
95
 lpi $f24_no
 cai
91
 loc -7
 lae cws+32
 sti 4
 loc 2
 lae cws+36
 sti 4
 lpi $f25_divs32
 cai
 lae cws+44
 loi 4
 lae cws+12
 sti 4
 lae cws+40
 loi 4
 lae cws+8
 sti 4
 lae c01_s0004
 lae cws+32
 sti 4
 lpi $f11_print
 cai
 lae cws+8
 loi 4
 loc -3
 beq *99
 bra *100
99
 lpi $f23_yes
 cai
 bra *96
100
 lpi $f24_no
 cai
96
 lae c01_s0005
 lae cws+32
 sti 4
 lpi $f11_print
 cai
 lae cws+12
 loi 4
 loc -1
 beq *104
 bra *105
104
 lpi $f23_yes
 cai
 bra *101
105
 lpi $f24_no
 cai
101
 loc 7
 lae cws+32
 sti 4
 loc -2
 lae cws+36
 sti 4
 lpi $f25_divs32
 cai
 lae cws+44
 loi 4
 lae cws+12
 sti 4
 lae cws+40
 loi 4
 lae cws+8
 sti 4
 lae c01_s0006
 lae cws+32
 sti 4
 lpi $f11_print
 cai
 lae cws+8
 loi 4
 loc -3
 beq *109
 bra *110
109
 lpi $f23_yes
 cai
 bra *106
110
 lpi $f24_no
 cai
106
 lae c01_s0007
 lae cws+32
 sti 4
 lpi $f11_print
 cai
 lae cws+12
 loi 4
 loc 1
 beq *114
 bra *115
114
 lpi $f23_yes
 cai
 bra *111
115
 lpi $f24_no
 cai
111
 loc -2147483648
 lae cws+32
 sti 4
 lpi $f28_neg32
 cai
 lae cws+36
 loi 4
 lae cws+16
 sti 4
 lae cws+16
 loi 4
 lae cws+20
 sti 4
 lae c01_s0008
 lae cws+32
 sti 4
 lpi $f11_print
 cai
 lae cws+20
 loi 4
 loc -2147483648
 beq *119
 bra *120
119
 lpi $f23_yes
 cai
 bra *116
120
 lpi $f24_no
 cai
116
 loc 128
 lae cws+32
 sti 1
 loc 255
 lae cws+33
 sti 1
 lpi $f26_divs8
 cai
 lae cws+35
 loi 1
 lae cws+25
 sti 1
 lae cws+34
 loi 1
 lae cws+24
 sti 1
 lae c01_s0009
 lae cws+32
 sti 4
 lpi $f11_print
 cai
 lae cws+24
 loi 1
 loc 128
 beq *124
 bra *125
124
 lpi $f23_yes
 cai
 bra *121
125
 lpi $f24_no
 cai
121
 lae c01_s000a
 lae cws+32
 sti 4
 lpi $f11_print
 cai
 lae cws+25
 loi 1
 loc 0
 beq *129
 bra *130
129
 lpi $f23_yes
 cai
 bra *126
130
 lpi $f24_no
 cai
126
 loc 32768
 lae cws+32
 sti 2
 loc 65535
 lae cws+34
 sti 2
 lpi $f27_divs16
 cai
 lae cws+38
 loi 2
 lae cws+28
 sti 2
 lae cws+36
 loi 2
 lae cws+26
 sti 2
 lae c01_s000b
 lae cws+32
 sti 4
 lpi $f11_print
 cai
 lae cws+26
 loi 2
 loc 32768
 beq *134
 bra *135
134
 lpi $f23_yes
 cai
 bra *131
135
 lpi $f24_no
 cai
131
 lae c01_s000c
 lae cws+32
 sti 4
 lpi $f11_print
 cai
 lae cws+28
 loi 2
 loc 0
 beq *139
 bra *140
139
 lpi $f23_yes
 cai
 bra *136
140
 lpi $f24_no
 cai
136
 ret 0
 end 64
 pro $main,0
 lol 4
 ste cowargv
 cal $f2___main
 loc 0
 ret 4
 end 0
 pro $cow_dvs4,0
 lol 0
 loc -1
 bne *1
 loc 0
 lol 4
 sbu 4
 ret 4
1
 lol 4
 lol 0
 dvi 4
 ret 4
 end 0
 pro $cow_rms4,0
 lol 0
 loc -1
 bne *1
 loc 0
 ret 4
1
 lol 4
 lol 0
 rmi 4
 ret 4
 end 0
