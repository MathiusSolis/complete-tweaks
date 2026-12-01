#!/usr/bin/env python3
# (needs `make` first: uses build/hyst.bin; also: sudo sysctl kernel.yama.ptrace_scope=0)
# Live preload-hysteresis patch for LEGO Star Wars TCS (Steam).  usage: hyst_live.py PID apply [factor] | factor F | revert | status
import os, signal, struct, sys
SITE, CAVE, FACT = 0x56084A, 0x750700, 0x7507C0
ORIG = bytes.fromhex('d944242083c40c')          # fld dword [esp+0x20]; add esp,0xc
HOOK = b'\xe9' + struct.pack('<i', CAVE - (SITE + 5)) + b'\x90\x90'
BIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'build', 'hyst.bin')
pid, cmd = int(sys.argv[1]), sys.argv[2]
mem = open(f'/proc/{pid}/mem', 'r+b', buffering=0)
def rd(a, n): mem.seek(a); return mem.read(n)
def wr(a, b):
    os.kill(pid, signal.SIGSTOP)
    try: mem.seek(a); mem.write(b)
    finally: os.kill(pid, signal.SIGCONT)
site = rd(SITE, 7)
if cmd == 'status':
    print('site', site.hex(), 'patched' if site == HOOK else 'original' if site == ORIG else 'UNKNOWN')
    print('factor', struct.unpack('<f', rd(FACT, 4))[0])
elif cmd == 'apply':
    f = float(sys.argv[3]) if len(sys.argv) > 3 else 0.5
    code = open(BIN, 'rb').read()
    if site != ORIG: sys.exit(f'site not original: {site.hex()}')
    if rd(CAVE, 0xc4) != b'\0' * 0xc4: sys.exit('cave not empty')
    wr(FACT, struct.pack('<f', f)); wr(CAVE, code); wr(SITE, HOOK)
    print('applied, factor', f)
elif cmd == 'factor':
    wr(FACT, struct.pack('<f', float(sys.argv[3]))); print('factor', sys.argv[3])
elif cmd == 'revert':
    if site == HOOK: wr(SITE, ORIG); print('reverted (cave left in place, unused)')
    else: print('not patched')
