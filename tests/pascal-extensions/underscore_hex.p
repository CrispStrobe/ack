program underscore_hex(output);
{ '_' in identifiers (ISO 10206) and Turbo Pascal '$' hex literals }
const
  max_value = $7F;
  low_mask = $0f;
  big = $7FFFFFFF;
var
  my_var, _lead, x_1_y: integer;
begin
  my_var := $FF;
  _lead := $10 + low_mask;
  x_1_y := my_var - max_value;
  writeln(my_var:1, ' ', _lead:1, ' ', x_1_y:1, ' ', big:1, ' ', $0:1, ' ', $AbC:1)
end.
