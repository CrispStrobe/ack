; Exercise actual buffered output, not merely native/Wasm byte equality.
; Named data stays in xdata; numeric ROM labels acquire the code-window bias.
; Each exported procedure has a distinct assembly-placement oracle.
 mes 2,2,2

stage_ram
 con 17767,30874
.101
 rom 4660,22136

 exp $stage_plain_address
 pro $stage_plain_address,0
 lae stage_ram
 ret 2
 end 0

 exp $stage_rom_address
 pro $stage_rom_address,0
 lae .101+2
 ret 2
 end 0

 exp $stage_rom_address_minus
 pro $stage_rom_address_minus,0
 lae .101-2
 ret 2
 end 0

 exp $stage_rom_word
 pro $stage_rom_word,0
 loe .101
 ret 2
 end 0

 exp $stage_rom_byte
 pro $stage_rom_byte,0
 lae .101
 loi 1
 ret 2
 end 0

 exp $stage_indirect_word
 pro $stage_indirect_word,0
 lol 0
 lol 2
 ads 2
 loi 2
 ret 2
 end 0

; A known absolute code address uses MOVC without a symbolic relocation.
 exp $stage_constant_byte
 pro $stage_constant_byte,0
 loc 32768
 loi 1
 ret 2
 end 0

; A byte store through a known ROM address retains its trap, even with -l.
 exp $stage_rom_store
 pro $stage_rom_store,0
 loc 1
 lae .101
 sti 1
 ret 0
 end 0

; Data inside a procedure also passes through its output buffer. The
; optimizer may move it, but the biased pointer must stay after its own
; .rom label, never before the procedure or in a different section.
 exp $stage_rom_pointer
 pro $stage_rom_pointer,0
.102
 rom .101
 loe .102
 ret 2
 end 0

; Bound the final tested procedure independently of end-of-file output.
 exp $stage_window_end
 pro $stage_window_end,0
 loc 0
 ret 2
 end 0
