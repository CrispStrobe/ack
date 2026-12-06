program p(output);
var s,t:set of 0..31; i:integer;
begin s:=[1,3,5..7]; t:=[3,6,9]; for i:=0 to 31 do if i in s*t then write(i,' '); writeln; if 9 in s+t then writeln('ok')
end.
