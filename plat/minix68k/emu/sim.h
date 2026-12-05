#ifndef ACK_MINIX68K_PILOT_SIM_H
#define ACK_MINIX68K_PILOT_SIM_H

unsigned int cpu_read_byte(unsigned int address);
unsigned int cpu_read_word(unsigned int address);
unsigned int cpu_read_long(unsigned int address);
unsigned int cpu_read_word_dasm(unsigned int address);
unsigned int cpu_read_long_dasm(unsigned int address);
void cpu_write_byte(unsigned int address, unsigned int value);
void cpu_write_word(unsigned int address, unsigned int value);
void cpu_write_long(unsigned int address, unsigned int value);
void cpu_instr_callback(int pc);

#endif
