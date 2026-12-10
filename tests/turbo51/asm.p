program asmtest;
{ Turbo51 inline assembly: asm blocks and Assembler routines, with the
  program's SFRs, bits, constants, globals, record fields and @labels }
const
  Five = 5;
  Mask = %00001111;
var
  cnt: Byte;
  w: Word;
  r: record a, b: Byte end;
  i: Integer;

procedure Bump; Assembler;
asm
  INC   cnt              { a Byte is a word here: its low byte }
end;

function Twice: Word; Assembler;
asm
  MOV   A, cnt
  ADD   A, cnt
  MOV   Result, A        // the low byte first
  MOV   Result+1, #0
end;

begin
  cnt := 3;
  Bump;
  Bump;
  writeln('cnt ', cnt);
  w := Twice;
  writeln('twice ', w);
  asm
    MOV   P1, #Five
    SETB  P1.7
    MOV   A, #Mask
    ADD   A, #0A0H;  MOV R7, #3
  @Loop:
    DJNZ  R7, @Loop
    MOV   r.b, A
    MOV   r.a, R7
  end;
  writeln('p1 ', P1, ' b ', r.b, ' a ', r.a);
  for i := 1 to 2 do
    asm
      INC  cnt
    end;
  writeln('cnt ', cnt)
end.
