program turbostrings;

{ Turbo Pascal strings in the places they are usually found: as
  components of arrays, as value and variable parameters, and in
  comparisons, truncating assignments and nested concatenations. }

type
    name = string[8];
    names = array [1..3] of name;

var
    a: names;
    i: integer;
    s: name;

procedure show(var v: name);
begin
    writeln('[', v, ']', length(v):3)
end;

procedure setit(s: name);
begin
    show(s)
end;

function firsts(s: name): char;
begin
    if length(s) > 0 then firsts := s[1] else firsts := '?'
end;

begin
    a[1] := 'alpha';
    a[2] := 'be' + 'ta';
    a[3] := 'x' + 'x';
    for i := 1 to 3 do show(a[i]);
    setit('value');
    a[1] := a[2] + a[3] + '!';
    show(a[1]);
    a[1] := a[1] + a[1];
    show(a[1]);
    s := '123456789';
    show(s);
    writeln(firsts(a[2]), firsts(''), firsts(a[3]));
    writeln(ord(a[1][0]):3, ord(a[1][1]):3);
    if (a[2] < a[3]) and (a[2] = 'beta') then writeln('ordered');
    if a[2] <> a[3] then writeln('different')
end.
