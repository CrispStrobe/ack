program negstringtype(output);

{ Malformed string[cap] type declarations must report diagnostics without
  crashing em_pc. }

type
    bad1 = foo[10];
    bad2 = string[foo];
    bad3 = integer[10];

begin
end.
