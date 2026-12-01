# Preload hysteresis, jumped to from 0x56084A in FUN_005606d0 (replaces: fld dword [esp+0x20]; add esp,0xc).
#
# FUN_005606d0 runs every frame and picks the level exit closest to the player; the section behind it is
# preloaded in the background. When two exits are about equally far (e.g. Episode I chapter 2, the pillars),
# the closest one keeps flipping and the game preloads A, C, A, C... nonstop.
#
# Context here: edi = current level, esi = exit index * 0x128, [esp+0x20] = distance to this exit just returned
# by 0x5b3c50, and the 3 arguments of that call are still on the stack.
# If this exit leads to the section that is already preloaded (0x55f500(edi)) or being preloaded ([0x93d84c]),
# its distance is multiplied by FACTOR (< 1), so the game keeps it until another exit is clearly closer.
.intel_syntax noprefix
.set FACTOR, 0x7507C0                   # float written by StutterFix.asi (PreloadHysteresis)
    add esp, 0xc
    pushad                              # distance now at [esp+0x14+0x20]
    mov edx, [edi+0x4698]               # exit list of the current level
    movsx ebx, word ptr [esi+edx+0xf0]  # level id behind this exit
    cmp ebx, [0x93d84c]                 # section being preloaded right now (-1 if none)
    je 1f
    push edi
    mov eax, 0x55f500                   # level id of the section already preloaded, or -1
    call eax
    add esp, 4
    cmp eax, ebx
    jne 2f
1:  fld dword ptr [esp+0x34]
    fmul dword ptr [FACTOR]
    fstp dword ptr [esp+0x34]
2:  popad
    fld dword ptr [esp+0x14]            # displaced instruction (same slot after add esp,0xc)
    push 0x560851                       # back to the compare that follows
    ret
