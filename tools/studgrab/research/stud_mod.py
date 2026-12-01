# stud_mod.py <pid> apply <level 0..2> <margin> | level <x> | margin <m> | revert | status
# level: 0 original; 0..1 floor pickup allowed after (1-x)*1.5 s; 1..2 floor always + mid-air after (2-x)*1.5 s
# mode 0 = original game, 1 = collect when a stud hits the floor in range, 2 = collect on any touch (also mid-air)
import struct, sys, os, signal
import os
A = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'build') + os.sep
HOOKS = [(0x46b910, bytes.fromhex('51d9eed81d64938700'), 0x750840, A + 'grab.bin'),
         (0x42cf20, bytes.fromhex('578b7c2408'),         0x750b00, A + 'touch.bin')]
HALF, MARGIN, MODE, FDELAY, ADELAY = 0x750a00, 0x750a04, 0x750a08, 0x750a0c, 0x750a10
SPAN = 1.5
def level_data(x):
    x = max(0.0, min(2.0, x))
    if x <= 0: return 0, 0.0, 0.0
    if x <= 1: return 1, (1 - x) * SPAN, 0.0
    return 2, 0.0, (2 - x) * SPAN
pid, cmd = int(sys.argv[1]), sys.argv[2]
with open(f"/proc/{pid}/mem", "r+b") as f:
    def rd(a, n): f.seek(a); return f.read(n)
    def wr(a, b): f.seek(a); f.write(b); f.flush()
    def jmp(src, dst, n): return b'\xe9' + struct.pack('<i', dst - (src + 5)) + b'\x90' * (n - 5)
    os.kill(pid, signal.SIGSTOP)
    try:
        if cmd == 'apply':
            wr(HALF, struct.pack('<ff', 0.5, float(sys.argv[4]))); m, fd, ad = level_data(float(sys.argv[3])); wr(FDELAY, struct.pack('<ff', fd, ad)); wr(MODE, bytes([m]))
            for site, orig, cave, binf in HOOKS:
                cur = rd(site, len(orig))
                if cur != orig: wr(site, orig)          # re-apply cleanly
                wr(cave, open(binf, 'rb').read()); wr(site, jmp(site, cave, len(orig)))
        elif cmd == 'level':
            m, fd, ad = level_data(float(sys.argv[3])); wr(FDELAY, struct.pack('<ff', fd, ad)); wr(MODE, bytes([m]))
        elif cmd == 'margin': wr(MARGIN, struct.pack('<f', float(sys.argv[3])))
        elif cmd == 'revert':
            for site, orig, _, _ in HOOKS: wr(site, orig)
    finally:
        os.kill(pid, signal.SIGCONT)
    for site, orig, _, _ in HOOKS:
        print(f"hook {site:#x}: {'ORIGINAL' if rd(site, len(orig)) == orig else 'patched'}")
    fd, ad = struct.unpack('<ff', rd(FDELAY, 8))
    print('mode byte', rd(MODE, 1)[0], ' floor delay', round(fd, 3), 's  air delay', round(ad, 3), 's  margin', round(struct.unpack('<f', rd(MARGIN, 4))[0], 3))
