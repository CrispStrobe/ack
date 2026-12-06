#
program checksum(output);
#include "crc16-type.p.inc"
var hi, lo, i, status: integer;
    inputBytes: packed array[1..9] of char;
    bytes: clcrcdata;
#ifdef CRISP_PASCAL_ONLY
#include "crc16.p.inc"
#else
{ The C89 adapter exports these two Pascal procedures. }
#include "crc16-external.p.inc"
#endif
begin
  inputBytes := '123456789';
  hi := 255; lo := 255; status := 0;
  for i := 1 to 8 do bytes[i] := inputBytes[i];
  clcrcblock(hi, lo, bytes, 8, status);
  if status = 0 then clcrcstep(hi, lo, ord(inputBytes[9]), status);
  if status = 0 then writeln(hi * 256 + lo:1)
  else writeln('CRC16 ERROR')
end.
