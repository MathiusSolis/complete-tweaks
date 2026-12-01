# Floor-hit hook (0x46b910 -> 0x750840). Data: 0x750a00 0.5, 0x750a04 margin, 0x750a08 mode byte (0 off, 1 floor, 2 floor+air),
# 0x750a0c floor delay (s), 0x750a10 air delay (s)
.intel_syntax noprefix
.text
    pushad
    cmp byte ptr ds:[0x750a08], 1
    jb orig
    mov edi, [esp+0x24]
    test edi, edi
    jz orig
    cmp dword ptr [edi+0x1c8], 0x46cc30
    jne orig
    test byte ptr [edi+0x144], 1
    jz orig
    movss xmm0, [edi+0xb4]
    comiss xmm0, dword ptr ds:[0x750a00]
    jbe orig
    movss xmm0, [edi+0xfc]
    comiss xmm0, dword ptr ds:[0x750a0c]
    jb orig
    .include "players.inc"
orig:
    popad
    push ecx
    fldz
    fcomp dword ptr ds:[0x879364]
    push 0x46b919
    ret
