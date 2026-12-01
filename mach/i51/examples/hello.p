{ The Pascal counterpart of hello.c: a greeting and three counter lines on
  the UART1 console. Kept short for the 256-byte xdata parts (stc89,
  stc15w): string constants live in xdata there, beside the EM stack. }
program hello(output);
var i: integer;
begin
  writeln('hello, Pascal');
  for i := 0 to 2 do
    writeln('tick ', i:1)
end.
