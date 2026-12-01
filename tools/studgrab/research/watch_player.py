# Log changes of player-state fields for 90 s
import struct, sys, time
pid = int(sys.argv[1]); f = open(f"/proc/{pid}/mem", "rb")
def u(a): f.seek(a); return struct.unpack('<I', f.read(4))[0]
def b(a): f.seek(a); return f.read(1)[0]
last = None; t0 = time.time()
while time.time() - t0 < 90:
    p = u(0x93d7f0)
    s = (hex(u(p+0x1fc)), b(p+0x28b), hex(b(p+0xe20)), hex(u(p+0x1f8))) if p else None
    if s != last: print(f"{time.time()-t0:6.2f}s 1fc={s[0]} 28b={s[1]} e20={s[2]} 1f8={s[3]}" if s else "no player", flush=True); last = s
    time.sleep(0.02)
