program packedfield(output);
type small = -32768..32767;
     cell = packed record
       first: char;
       half: small;
       middle: char;
       another: small;
       full: integer;
     end;
var a: array[1..3] of cell;
    i, sum: integer;
begin
  for i := 1 to 3 do begin
    a[i].first := chr(64+i);
    a[i].half := -1200-i;
    a[i].middle := chr(96+i);
    a[i].another := 2300+i;
    a[i].full := 40000+i;
  end;
  sum := 0;
  for i := 1 to 3 do begin
    if (ord(a[i].first) <> 64+i) or
       (a[i].half <> -1200-i) or
       (ord(a[i].middle) <> 96+i) or
       (a[i].another <> 2300+i) then writeln('FAIL packed field');
    sum := sum+a[i].full;
  end;
  if sum <> 120006 then writeln('FAIL packed sum');
  writeln('CPEM packed fields OK')
end.
