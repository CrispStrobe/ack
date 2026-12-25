! SPDX-License-Identifier: BSD-3-Clause
! Copyright (c) 2019-2021 Raspberry Pi (Trading) Ltd.
!
! ACK Thumb port of pico-sdk boot2_generic_03h.S and exit_from_boot2.S
! at a1438dff1d38bd9c65dbd693f0e5db4b9ae91779.
!
! Redistribution and use in source and binary forms, with or without modification, are permitted provided that the
! following conditions are met:
!
! 1. Redistributions of source code must retain the above copyright notice, this list of conditions and the following
!    disclaimer.
!
! 2. Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following
!    disclaimer in the documentation and/or other materials provided with the distribution.
!
! 3. Neither the name of the copyright holder nor the names of its contributors may be used to endorse or promote products
!    derived from this software without specific prior written permission.
!
! THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES,
! INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
! DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL,
! SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
! SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY,
! WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF
! THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

! The ROM enters the first instruction of the checked SRAM copy with LR=0.
! A normal call returns through LR. The build pads this code and appends the CRC.

.sect .text
.sect .rom
.sect .data
.sect .bss

.sect .text
.thumb_func
_stage2_boot:
    push {lr}
    ldr r3, =0x18000000         ! XIP_SSI_BASE
    movs r1, #0
    str r1, [r3, #8]           ! Disable SSI.
    movs r1, #2
    str r1, [r3, #20]          ! BAUDR: clk_sys / 2.
    ldr r1, =0x001f0300        ! CTRLR0: 32-bit standard SPI, EEPROM read.
    str r1, [r3, #0]
    ldr r1, =0x03000218        ! SPI_CTRLR0: 03h command, 24-bit address.
    ldr r0, =0x180000f4
    str r1, [r0]
    movs r1, #0
    str r1, [r3, #4]           ! CTRLR1: one 32-bit frame.
    movs r1, #1
    str r1, [r3, #8]           ! Enable SSI.

    pop {r0}
    cmp r0, #0
    beq vector_into_flash
    bx r0

vector_into_flash:
    ldr r0, =0x10000100
    ldr r1, =0xe000ed08        ! VTOR
    str r0, [r1]
    .data2 0xc803              ! LDMIA r0, {r0,r1}: application SP and reset vector.
    .data2 0xf380, 0x8808      ! MSR MSP, r0 (ACK Thumb assembler lacks MSR).
    bx r1
    .ltorg
