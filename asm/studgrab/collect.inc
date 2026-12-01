    # collect stud edi for player ebx with the game's own sequence, then return from the hooked callback
    sub esp, 0x40
    mov ebp, esp
    lea ecx, [ebp]
    push ecx
    movsx edx, word ptr [edi+0x13e]
    push edx
    mov eax, 0x46c610
    call eax
    add esp, 8
    push 1
    push ebx
    movzx eax, byte ptr [ebp+0x16]
    push eax
    movzx eax, byte ptr [ebp+0x25]
    push eax
    lea eax, [edi+0x30]
    push eax
    push dword ptr ds:[0x802c54]
    mov eax, 0x46b1d0
    call eax
    add esp, 0x18
    push 2
    push edi
    mov eax, 0x64ac90
    call eax
    add esp, 8
    add esp, 0x40
    popad
    ret
