 mes 2,4,4
 con 17
leading_data
 con 23
 rom 19
leading_rom
 rom 29
 bss 8,0,1
leading_bss
 bss 8,0,1
 con 31
resumed_data
 con 37
 rom 41
resumed_rom
 rom 43
 exp $fragment_values
 pro $fragment_values,0
 loe leading_data+-4
 lol 0
 sti 4
 loe leading_data
 lol 0
 adp 4
 sti 4
 loe leading_rom+-4
 lol 0
 adp 8
 sti 4
 loe leading_rom
 lol 0
 adp 12
 sti 4
 loe leading_bss+-8
 lol 0
 adp 16
 sti 4
 loe leading_bss+4
 lol 0
 adp 20
 sti 4
 loe resumed_data+-4
 lol 0
 adp 24
 sti 4
 loe resumed_data
 lol 0
 adp 28
 sti 4
 loe resumed_rom+-4
 lol 0
 adp 32
 sti 4
 loe resumed_rom
 lol 0
 adp 36
 sti 4
 ret 0
 end 0

 exp $default_address
 pro $default_address,0
 lae 0
 ret 4
 end 0

 exp $optional_address
 pro $optional_address,0
 hol 64,-32768,0
 lae 0
 ret 4
 end 0

 exp $optional_accesses
 pro $optional_accesses,0
 loc 305419896
 ste 0
 loc 99
 ste 4
 loe 0
 lol 0
 sti 4
 ine 0
 loe 0
 lol 0
 adp 4
 sti 4
 dee 0
 zre 4
 loe 4
 lol 0
 adp 8
 sti 4
 lde 0
 sde 8
 lde 8
 lol 0
 adp 12
 sti 8
 lae 0
 lol 0
 adp 20
 sti 4
 ret 0
 end 0

 hol 64,0,1
 exp $zero_address
 pro $zero_address,0
 lae 0
 ret 4
 end 0

 exp $byte_address
 pro $byte_address,0
 hol 64,173U1,1
 lae 0
 ret 4
 end 0

 exp $half_address
 pro $half_address,0
 hol 64,4660U2,1
 lae 0
 ret 4
 end 0

 exp $word_address
 pro $word_address,0
 hol 64,-2147483648,1
 lae 0
 ret 4
 end 0

 exp $wide_address
 pro $wide_address,0
 hol 64,305419896U8,1
 lae 0
 ret 4
 end 0

 exp $float_address
 pro $float_address,0
 hol 64,1.5F4,1
 lae 0
 ret 4
 end 0

 exp $double_address
 pro $double_address,0
 hol 64,1.5F8,1
 lae 0
 ret 4
 end 0

 exa anchor
anchor
 con 17,23
 exp $pointer_address
 pro $pointer_address,0
 hol 64,anchor+4,1
 lae 0
 ret 4
 end 0

.100
 con 19,29
 exp $numeric_target
 pro $numeric_target,0
 lae .100+4
 ret 4
 end 0
 exp $numeric_address
 pro $numeric_address,0
 hol 64,.100+4,1
 lae 0
 ret 4
 end 0

 exp $sentinel
 pro $sentinel,0
 loc 7
 ret 4
 end 0
 exp $procedure_address
 pro $procedure_address,0
 hol 64,$sentinel,1
 lae 0
 ret 4
 end 0

 exp $label_address
 pro $label_address,0
 hol 64,*1,1
1
 lae 0
 ret 4
 end 0

 exp $label_target
 pro $label_target,0
 loe 0
 ret 4
 end 0
