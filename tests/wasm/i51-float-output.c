/* Exercise binary32 constants and floating helpers inside a buffered procedure.
 * These definitions stay external so the frontend must emit their values. */
float stage_factor = 0.1f;
float stage_offset = 1.5f;

float stage_float(float value)
{
    return value * stage_factor + stage_offset;
}

int main(void)
{
    return stage_float(2.0f) != 1.7f;
}
