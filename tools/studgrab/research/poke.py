# poke.py <pid> <addr> <float>   -> write a float into the running game (prints old value)
import struct, sys
pid, addr, val = int(sys.argv[1]), int(sys.argv[2], 16), float(sys.argv[3])
with open(f"/proc/{pid}/mem", "r+b") as f:
    f.seek(addr); old = struct.unpack('<f', f.read(4))[0]
    f.seek(addr); f.write(struct.pack('<f', val))
    f.seek(addr); new = struct.unpack('<f', f.read(4))[0]
print(f"{addr:#x}: {old} -> {new}")
