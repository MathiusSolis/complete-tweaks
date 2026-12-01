# Find code references to an address (imm32 / disp32) and print the containing function start (last 'push ebp'/CC padding heuristic).
import sys, struct, capstone
d = open(sys.argv[1], 'rb').read()
BASE=0x400000; TEXT=(0x1000,0x351000)
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
def funcstart(va):
    o = va-BASE
    while o > TEXT[0]:
        if d[o-1] == 0xCC or (d[o-1]==0xC3 and d[o]!=0xCC and o%16==0): return o+BASE
        o -= 1
    return None
for a in sys.argv[2:]:
    t = int(a,16); pat = struct.pack('<I', t); i = TEXT[0]
    print(f"== {t:#x}")
    while True:
        i = d.find(pat, i, TEXT[1])
        if i < 0: break
        # find instruction start containing it
        for back in range(1,8):
            s=i-back; ins=next(md.disasm(d[s:s+15], s+BASE), None)
            if ins and s+ins.size > i >= s: 
                print(f"  {ins.address:#x}: {ins.mnemonic} {ins.op_str}   (func ~{funcstart(ins.address):#x})"); break
        i += 1
