program motor_test;
label 900, 999;
var motor, status: integer;
function ClMotorBegin(enable, input1, input2: integer): integer; extern;
function ClMotorForward(motor: integer): integer; extern;
function ClMotorReverse(motor: integer): integer; extern;
function ClMotorCoast(motor: integer): integer; extern;
function ClMotorBrake(motor: integer): integer; extern;
function ClDelayMs(milliseconds: integer): integer; extern;
procedure MotorOk; extern;
procedure MotorError; extern;
begin
  motor := ClMotorBegin(9, 4, 5);
  if motor < 0 then goto 900;
  if ClDelayMs(40) <> 0 then goto 900;
  if ClMotorForward(motor) <> 0 then goto 900;
  if ClDelayMs(250) <> 0 then goto 900;
  if ClMotorCoast(motor) <> 0 then goto 900;
  if ClDelayMs(160) <> 0 then goto 900;
  if ClMotorReverse(motor) <> 0 then goto 900;
  if ClDelayMs(260) <> 0 then goto 900;
  if ClMotorBrake(motor) <> 0 then goto 900;
  if ClDelayMs(120) <> 0 then goto 900;
  if ClMotorCoast(motor) <> 0 then goto 900;
  MotorOk;
  goto 999;
900:
  if motor >= 0 then
  begin
    status := ClMotorCoast(motor);
    if status <> 0 then
    begin
      MotorError;
      goto 999
    end
  end;
  MotorError;
999:
end.
