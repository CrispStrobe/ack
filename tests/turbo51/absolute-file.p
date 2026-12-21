program AbsoluteFile;

var
  Serial: Text XDATA absolute $0080;

procedure OutputCharacter; Assembler;
asm
  CLR TI
  MOV SBUF, A
@Wait:
  JNB TI, @Wait
end;

begin
  SCON := $50;
  TI := True;
  Assign(Serial, OutputCharacter);
  Writeln(Serial, 'absolute XDATA file')
end.
