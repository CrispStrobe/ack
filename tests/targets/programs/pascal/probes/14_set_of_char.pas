program p(output);
var v:set of char; c:char; n:integer;
begin v:=['a','e','i','o','u']; n:=0; for c:='a' to 'z' do if c in v then n:=n+1; writeln(n)
end.
