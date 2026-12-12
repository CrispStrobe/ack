program leantry;
{ -T's lean start: a try in the main program stores the main program's
  frame for the raise that ends in it.
  not on: stc89 stc15w (the exceptions need more XRAM than they have) }

procedure Fail;
begin
  raise Exception.Create('x')
end;

begin
  try
    Fail;
    writeln('not here')
  except
    writeln('caught')
  end;
  writeln('done')
end.
