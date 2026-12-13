 mes 2,4,4
 pro $choice,0
 mes 9,4
 lol 0
 zne *1
 loc 9
 ret 4
1
 lol 0
 loc 1
 bne *2
 loc 13
 ret 4
2
 loc 20
 ret 4
 end 0
 exp $main
 pro $main,8
 mes 9,0
 zrl -8
 zrl -4
1
 lol -4
 cal $choice
 asp 4
 lfr 4
 lol -8
 adi 4
 stl -8
 inl -4
 lol -4
 loc 3
 blt *1
 lol -8
 lae format
 cal $printf
 asp 8
 lol -8
 ret 4
 end 8
format
 rom '%d\012\000'
