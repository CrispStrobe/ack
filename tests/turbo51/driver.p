program Driver;
{ Turbo51 Assign(f, WriteProc): text files written through a procedure,
  the program's only files (no OUTPUT, no reset or rewrite), so the
  flush is the driver-only one (libpc drv.c _dflush1). One driver in
  assembly (the character in A), one in Pascal (a word parameter). }
var
  Serial, Upper: Text;
  i: Integer;

procedure ToSerial; Assembler;
asm
  CLR   TI
  MOV   SBUF, A
@Wait:
  JNB   TI, @Wait
end;

procedure ToUpper(c: Integer);
begin
  { The callback can inspect the byte that was flushed. }
  if c <> Ord(Upper^) then
    c := Ord('!');
  if (c >= Ord('a')) and (c <= Ord('z')) then
    c := c - 32;
  TI := False;
  SBUF := c;
  while not TI do
    ;
end;

begin
  SCON := $50;
  TI := True;
  Assign(Serial, ToSerial);
  Assign(Upper, ToUpper);
  Writeln(Serial, 'driver ', 42);
  Write(Upper, 'shout');
  Writeln(Upper, ' ', -7);
  for i := 1 to 3 do
    Write(Serial, i, ' ');
  Writeln(Serial);
  Writeln(Serial, '[', i > 2:6, '][', False, ']');
  Write(Serial, 'no newline at the end')
end.
