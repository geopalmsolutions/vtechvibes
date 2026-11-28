// ARM32 entry at 0x00500010. No graphics, firmware writes, or file creation.
// The builder appends signatures, paths, and one-use marker contents.
// Every firmware call is through the app API table observed in FreeDraw.
push {r4-r10, lr}
sub sp, sp, #64
mov r4, #0x6b0
adr r5, signatures
mov r6, #5
check_function:
    ldr r7, [r5], #4
    ldr r7, [r4, r7]
    cmp r7, #0x10000
    blo finish
    cmp r7, #0x400000
    bhs finish
    tst r7, #3
    bne finish
    mov r8, #4
check_word:
    ldr r0, [r7], #4
    ldr r1, [r5], #4
    cmp r0, r1
    bne finish
    subs r8, r8, #1
    bne check_word
    subs r6, r6, #1
    bne check_function
mov r8, #0
try_path:
    cmp r8, #0
    adreq r0, path_a
    adrne r0, path_f
    mov r1, #2
    ldr r3, [r4, #0xc18]
    blx r3
    cmp r0, #0
    blt next_path
    mov r6, r0
    mov r1, sp
    mov r2, #64
    ldr r3, [r4, #0xc20]
    blx r3
    cmp r0, #64
    bne close_next
    adr r5, pending_marker
    mov r7, sp
    mov r9, #16
check_marker:
    ldr r0, [r5], #4
    ldr r1, [r7], #4
    cmp r0, r1
    bne close_next
    subs r9, r9, #1
    bne check_marker
    mov r0, r6
    mov r1, #0
    mov r2, #0
    ldr r3, [r4, #0xc2c]
    blx r3
    cmp r0, #0
    bne close_next
    mov r0, r6
    adr r1, executed_marker
    mov r2, #64
    ldr r3, [r4, #0xc24]
    blx r3
    mov r0, r6
    ldr r3, [r4, #0xc1c]
    blx r3
    b finish
close_next:
    mov r0, r6
    ldr r3, [r4, #0xc1c]
    blx r3
next_path:
    add r8, r8, #1
    cmp r8, #2
    blo try_path
finish:
    mov r0, #0
    add sp, sp, #64
    pop {r4-r10, pc}
