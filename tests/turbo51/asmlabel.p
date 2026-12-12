(* Turbo51: an asm block jumps to a label of the statements around it *)
program l;
label Skip;
var b: Byte; n: Integer;
begin
  n := 0;
  for b := 1 to 3 do
  begin
    asm
      MOV  A, b
      CJNE A, #2, Skip
    end;
    n := n + 10;
  Skip:
    n := n + 1;
  end;
  writeln(n);
end.
