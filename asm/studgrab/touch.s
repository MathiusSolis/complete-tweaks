# Per-frame hook (0x42cf20 -> 0x750b00): mid-air touch pickup when mode byte == 2 and age >= air delay
.intel_syntax noprefix
.text
    pushad
    cmp byte ptr ds:[0x750a08], 2
    jne orig
    mov edi, [esp+0x24]
    test edi, edi
    jz orig
    cmp dword ptr [edi+0x1c8], 0x46cc30
    jne orig
    mov eax, [edi+0x144]
    and eax, 3
    cmp eax, 1
    jne orig
    movss xmm0, [edi+0xfc]
    comiss xmm0, dword ptr ds:[0x750a10]
    jb orig
    .include "players.inc"
orig:
    popad
    push edi
    mov edi, [esp+8]
    push 0x42cf25
    ret
