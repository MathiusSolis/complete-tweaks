# airflag.py <pid> on|off : set/clear bit 0x2000 in the character data (+0x54 -> +4) of every player character
import struct, sys
pid, mode = int(sys.argv[1]), sys.argv[2]
with open(f"/proc/{pid}/mem", "r+b") as f:
    def u(a): f.seek(a); return struct.unpack('<I', f.read(4))[0]
    def w(a, v): f.seek(a); f.write(struct.pack('<I', v)); f.flush()
    n, base = u(0x93d500), u(0x93d504)
    for i in range(n):
        c = base + i * 0x10d8; fl = u(c + 0x1fc)
        if fl & 1 and fl & 0x80:
            d = u(c + 0x54) + 4; old = u(d)
            w(d, old | 0x2000 if mode == 'on' else old & ~0x2000)
            print(f"char {i}: data+4 @ {d:#x} {old:#x} -> {u(d):#x}")
            open("airflag.log","a").write(f"{mode} {d:#x} {old:#x}\n")
