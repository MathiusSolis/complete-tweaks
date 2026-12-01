    mov esi, 0x93d7f0
ploop:
    mov ebx, [esi]
    test ebx, ebx
    jz pnext
    mov eax, [ebx+0x1fc]
    and eax, 0x1081
    cmp eax, 0x1081
    jne pnext
    cmp byte ptr [ebx+0x28b], 0
    jne pnext
    movss xmm1, [edi+0xe4]
    addss xmm1, dword ptr ds:[0x750a04]
    movss xmm0, [edi+0x30]
    movss xmm2, xmm0
    addss xmm2, xmm1
    comiss xmm2, [ebx+0x178]
    jb pnext
    subss xmm0, xmm1
    comiss xmm0, [ebx+0x184]
    ja pnext
    movss xmm0, [edi+0x34]
    movss xmm2, xmm0
    addss xmm2, xmm1
    comiss xmm2, [ebx+0x17c]
    jb pnext
    subss xmm0, xmm1
    comiss xmm0, [ebx+0x188]
    ja pnext
    movss xmm0, [edi+0x38]
    movss xmm2, xmm0
    addss xmm2, xmm1
    comiss xmm2, [ebx+0x180]
    jb pnext
    subss xmm0, xmm1
    comiss xmm0, [ebx+0x18c]
    ja pnext
    .include "collect.inc"
pnext:
    add esi, 4
    cmp esi, 0x93d7f8
    jb ploop
