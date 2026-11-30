 mes 2,4,4
 exp $probe_sig
 exp $probe_lim
 exp $probe_cai
 exp $probe_frame
 exp $probe_load12
 exp $probe_array
 exp $probe_trap
 inp $callee
 inp $child
 inp $handler
 inp $handler2
 exa trap_seen
trap_seen
 bss 4,0,0
_data
 con 11,22,33
_desc
 con -2,5,4
_array
 con 3,5,7,9,11,13
 pro $probe_sig,0
 lpi $handler
 sig
 loc 0
 cmp
 zne *1
 lpi $handler2
 sig
 lpi $handler
 cmp
 zne *1
 loc 0
 sig
 lpi $handler2
 cmp
 zne *1
 loc 0
 ret 4
1
 loc 1
 ret 4
 end
 pro $probe_lim,0
 loc 1234
 sim
 loc 55
 lim
 adi 4
 ret 4
 end
 pro $probe_cai,0
 lpi $callee
 cai
 lfr 4
 ret 4
 end
 pro $callee,0
 loc 42
 ret 4
 end
 pro $probe_frame,0
 lor 0
 dup 4
 str 0
 cal $child
 asp 4
 lfr 4
 ret 4
 end
 pro $child,0
 lxl 1
 lol 0
 cmp
 tne
 ret 4
 end
 pro $probe_load12,0
 lae _data
 loi 12
 asp 8
 ret 4
 end
 pro $probe_array,0
 lae _array
 loc 1
 lae _desc
 aar 4
 loi 4
 ret 4
 end
 pro $probe_trap,0
 lpi $handler
 sig
 asp 4
 loc 73
 trp
 loe trap_seen
 ret 4
 end
 pro $handler,0
 lol 0
 ste trap_seen
 rtt
 end
 pro $handler2,0
 rtt
 end
 exp $probe_sp
 exp $probe_dynlar
 exp $probe_dynsar
 exp $probe_dynlar12
 exp $probe_dynsar12
 exp $probe_set
 pro $probe_sp,0
 lor 1
 str 1
 loc 99
 ret 4
 end
 pro $probe_dynlar,0
 lae _array
 loc 1
 lol 0
 lar 4
 ret 4
 end
 pro $probe_dynsar,0
 loc 123456
 lae _array
 loc 1
 lol 0
 sar 4
 lae _array
 loc 1
 lae _desc
 lar 4
 ret 4
 end
 pro $probe_dynlar12,0
 lae _data
 loc 0
 lol 0
 lar 4
 asp 8
 ret 4
 end
 pro $probe_dynsar12,0
 loc 333
 loc 222
 loc 111
 lae _data
 loc 0
 lol 0
 sar 4
 lae _data
 adp 8
 loi 4
 ret 4
 end
 pro $probe_set,0
 loc 31
 set 4
 loc 31
 inn 4
 ret 4
 end

 exp $probe_load12ind
 exp $probe_set8
 exp $probe_cms8
 pro $probe_load12ind,0
 lol 0
 loi 12
 asp 8
 ret 4
 end
 pro $probe_set8,0
 loc 63
 set 8
 loc 32
 set 8
 ior 8
 loc 63
 inn 8
 ret 4
 end
 pro $probe_cms8,0
 loc 7
 set 8
 dup 8
 cms 8
 tne
 ret 4
 end
 exp $probe_dup8
 exp $probe_zer32
 exp $probe_lxl2
 exp $probe_lxa2
 exp $probe_rotate
 pro $probe_dup8,0
 lae _data
 loi 8
 dup 8
 ret 4
 end
 pro $probe_zer32,0
 zer 32
 ret 4
 end
 pro $probe_lxl2,0
 lxl 2
 ret 4
 end
 pro $probe_lxa2,0
 lxa 2
 ret 4
 end
 pro $probe_rotate,0
 loc 305419896
 loc 8
 rol 4
 loc 16
 ror 4
 ret 4
 end
 exp $probe_ldf8
 exp $probe_sdf8
 pro $probe_ldf8,0
 lae _data
 ldf 0
 ret 4
 end
 pro $probe_sdf8,0
 loc 222
 loc 111
 lae _data
 sdf 0
 lae _data
 adp 4
 loi 4
 ret 4
 end
