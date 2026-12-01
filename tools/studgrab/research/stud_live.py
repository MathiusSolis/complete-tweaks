# stud_live.py <pid> apply <value> | set <value> | revert
# Live test: only objects whose "came to rest" callback is the stud one (0x46cc30) use their own threshold.
import struct, sys, os, signal, capstone
SITE, BACK, CAVE, VAL = 0x64ed84, 0x64ed8a, 0x750800, 0x750830
ORIG = bytes.fromhex('d905e0028100')
def jmp(src, dst): return b'\xe9' + struct.pack('<i', dst - (src + 5))
cave = (bytes.fromhex('81bec8010000') + struct.pack('<I', 0x46cc30) +   # cmp [esi+0x1c8], 0x46cc30
        b'\x75\x0b' +                                                     # jne orig
        b'\xd9\x05' + struct.pack('<I', VAL) +                            # fld [stud value]
        jmp(CAVE + 0x12, BACK) +
        ORIG + jmp(CAVE + 0x1d, BACK))
pid, cmd = int(sys.argv[1]), sys.argv[2]
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
with open(f"/proc/{pid}/mem", "r+b") as f:
    def rd(a, n): f.seek(a); return f.read(n)
    def wr(a, b): f.seek(a); f.write(b); f.flush()
    os.kill(pid, signal.SIGSTOP)
    try:
        if cmd == 'apply':
            assert rd(SITE, 6) == ORIG, 'unexpected bytes at site'
            wr(VAL, struct.pack('<f', float(sys.argv[3]))); wr(CAVE, cave)
            wr(SITE, jmp(SITE, CAVE) + b'\x90')
        elif cmd == 'set':
            wr(VAL, struct.pack('<f', float(sys.argv[3])))
        elif cmd == 'revert':
            wr(SITE, ORIG)
    finally:
        os.kill(pid, signal.SIGCONT)
    for a, n in ((SITE, 6), (CAVE, 0x22)):
        for i in md.disasm(rd(a, n), a): print(f"{i.address:#x} {i.mnemonic} {i.op_str}")
    print('stud value', struct.unpack('<f', rd(VAL, 4))[0], ' global', struct.unpack('<f', rd(0x8102e0, 4))[0])
