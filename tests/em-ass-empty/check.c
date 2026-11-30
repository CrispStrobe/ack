extern unsigned char con_bytes[], rom_bytes[];
extern int con_alias[], con_value[], rom_alias[], rom_value[];

int main(void)
{
    return con_bytes[0] != 'A' || con_bytes[1] != 'B' || con_bytes[2] != 0
        || rom_bytes[0] != 'C' || rom_bytes[1] != 'D' || rom_bytes[2] != 0
        || con_alias[0] != 1234 || con_value[0] != 1234
        || rom_alias[0] != 3456 || rom_value[0] != 3456;
}
