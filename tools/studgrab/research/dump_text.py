# Copy the SteamStub-decrypted .text/.rdata from the running game into a copy of the exe.
import sys, shutil
pid, exe, out = int(sys.argv[1]), sys.argv[2], sys.argv[3]
BASE = 0x400000
secs = [(0x1000, 0x350000, 0x1000), (0x351000, 0x9e000, 0x351000)]  # (rva, size, file offset)
shutil.copyfile(exe, out)
with open(f"/proc/{pid}/mem", "rb") as m, open(out, "r+b") as f:
    for rva, size, off in secs:
        m.seek(BASE + rva); data = m.read(size)
        f.seek(off); f.write(data)
        print(f"rva {rva:#x}: {len(data):#x} bytes")
