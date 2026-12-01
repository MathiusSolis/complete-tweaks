# gdb -p <pid> -batch -x full_trace.py   (env TRACE_SECS, TRACE_OUT; main thread = pid)
# One trace with everything: frame timestamps (0x64eb00), every file the game asks its VFS for (with caller and
# thread), and every main-thread wait (NtDelayExecution / NtWaitForSingleObject / NtWaitForMultipleObjects) with
# timeout, PE-stack callers and the preload state [0x93d84c], plus lock waits (critical sections / SRW / WaitOnAddress)
# with the lock owner. ntdll addresses are read from the mapped DLL.
import gdb, os, struct, time
OUT = open(os.environ.get('TRACE_OUT', 'full.log'), 'w', buffering=1)
SECS = float(os.environ.get('TRACE_SECS', '120'))
inf = gdb.selected_inferior(); MAIN = inf.pid
def rd(a, n): return bytes(inf.read_memory(a, n))
def u32(a): return struct.unpack('<I', rd(a, 4))[0]
CODE, NTDLL = [], None
for l in open(f'/proc/{inf.pid}/maps'):
    p = l.split()
    if len(p) < 6: continue
    n = p[-1].lower(); lo, hi = (int(x, 16) for x in p[0].split('-'))
    if n.endswith('i386-windows/ntdll.dll') and NTDLL is None: NTDLL = lo
    if 'x' in p[1]:
        t = 'exe' if n.endswith('legostarwarssaga.exe') else 'st' if n.endswith('sagatweaks.asi') else 'd3d9' if n.endswith('d3d9.dll') else None
        if t == 'exe': lo, hi = max(lo, 0x401000), min(hi, 0x751000)
        if t and lo < hi: CODE.append((lo, hi, t))
def export(base, names):
    pe = base + u32(base + 0x3c); ed = base + u32(pe + 0x78)
    nn, af, anp, aop = u32(ed + 0x18), u32(ed + 0x1c), u32(ed + 0x20), u32(ed + 0x24); r = {}
    for i in range(nn):
        nm = rd(base + u32(base + anp + 4 * i), 40).split(b'\0')[0].decode()
        if nm in names: r[nm] = base + u32(base + af + 4 * struct.unpack('<H', rd(base + aop + 2 * i, 2))[0])
    return r
def tag(w):
    for lo, hi, n in CODE:
        if lo <= w < hi: return n
def callers(esp, n=8):
    stk = rd(esp, 0x400); fr = []
    for i in range(0, len(stk), 4):
        w = struct.unpack('<I', stk[i:i + 4])[0]; t = tag(w)
        if t: fr.append(f'{t}:{w:x}')
        if len(fr) >= n: break
    return ','.join(fr)
def esp(): return int(gdb.parse_and_eval('$esp')) & 0xffffffff
def cstr(a):
    try: return rd(a, 160).split(b'\0')[0].decode('latin1')
    except gdb.MemoryError: return '?'
def done(): return time.monotonic() > DEADLINE
class Vfs(gdb.Breakpoint):
    def __init__(s, a, l, o): super().__init__(f'*{a:#x}', internal=True); s.l, s.o = l, o
    def stop(s):
        e = esp(); lwp = gdb.selected_thread().ptid[1]
        OUT.write(f"{time.monotonic():.4f} {s.l} {cstr(u32(e + s.o))} | lwp={lwp} {callers(e, 10)}\n"); return done()
class Wait(gdb.Breakpoint):
    def __init__(s, a, l, o): super().__init__(f'*{a:#x}', internal=True); s.l, s.o = l, o
    def stop(s):
        if gdb.selected_thread().ptid[1] != MAIN: return done()
        e = esp()
        try:
            tp = u32(e + s.o); tmo = 'inf' if tp == 0 else f"{-struct.unpack('<q', rd(tp, 8))[0] / 1e4:.2f}ms"
        except gdb.MemoryError: tmo = '?'
        pre = struct.unpack('<i', rd(0x93d84c, 4))[0]
        OUT.write(f"{time.monotonic():.4f} {s.l} {tmo} pre={pre} {callers(e)}\n"); return done()
class LockWait(gdb.Breakpoint):
    # Wine critical-section / SRW / WaitOnAddress slow paths. arg1 = address waited on (or keyed-event handle).
    # For NtWaitForKeyedEvent the key (arg2) is usually the CRITICAL_SECTION address. If the value looks like a
    # CRITICAL_SECTION, log its OwningThread (+0x0C) and RecursionCount (+0x08).
    def __init__(s, a, l, argi): super().__init__(f'*{a:#x}', internal=True); s.l, s.argi = l, argi
    def stop(s):
        if gdb.selected_thread().ptid[1] != MAIN: return done()
        e = esp(); arg = u32(e + 4 * s.argi); info = ''
        for cs in (arg, arg - 0x14, arg - 0x10):        # address may point at a field inside the CS
            try:
                owner, rec = u32(cs + 0x0c), struct.unpack('<i', rd(cs + 8, 4))[0]
                if 0 < owner < 0x100000 and 0 < rec < 64:
                    info = f' cs={cs:#x} owner={owner:#x} rec={rec}'; break
            except gdb.MemoryError: pass
        pre = struct.unpack('<i', rd(0x93d84c, 4))[0]
        OUT.write(f"{time.monotonic():.4f} {s.l} arg={arg:#x}{info} pre={pre} {callers(e, 16)}\n"); return done()
class Frame(gdb.Breakpoint):
    def __init__(s): super().__init__('*0x64eb00', internal=True)
    def stop(s): OUT.write(f"{time.monotonic():.4f} F\n"); return done()
for a, l, o in ((0x4FA3F0, 'open', 4), (0x4FD5D0, 'read', 4), (0x4FA690, 'size', 4), (0x69A460, 'wav', 8)): Vfs(a, l, o)
nt = export(NTDLL, {'NtDelayExecution', 'NtWaitForSingleObject', 'NtWaitForMultipleObjects'})
Wait(nt['NtDelayExecution'], 'delay', 8); Wait(nt['NtWaitForSingleObject'], 'wait1', 12); Wait(nt['NtWaitForMultipleObjects'], 'waitN', 20)
lk = export(NTDLL, {'NtWaitForAlertByThreadId', 'NtWaitForKeyedEvent', 'RtlWaitOnAddress'})
if 'NtWaitForAlertByThreadId' in lk: LockWait(lk['NtWaitForAlertByThreadId'], 'alertwait', 1)
if 'NtWaitForKeyedEvent' in lk: LockWait(lk['NtWaitForKeyedEvent'], 'keyedwait', 2)
if 'RtlWaitOnAddress' in lk: LockWait(lk['RtlWaitOnAddress'], 'waitaddr', 1)
nt.update(lk)
Frame()
for sig in ('SIGUSR1','SIGUSR2','SIGSEGV','SIGILL','SIGBUS','SIGFPE','SIGALRM','SIGIO','SIGPIPE','SIGCHLD','SIGQUIT','SIGTERM','SIGPWR','SIGXCPU','SIGWINCH'):
    gdb.execute(f'handle {sig} nostop noprint pass', to_string=True)
gdb.execute('handle SIGINT stop noprint nopass', to_string=True)
DEADLINE = time.monotonic() + SECS
OUT.write(f"{time.monotonic():.4f} start ntdll={NTDLL:#x} " + ' '.join(f'{k}={v:#x}' for k, v in nt.items()) + "\n")
while time.monotonic() <= DEADLINE:
    try: gdb.execute('continue', to_string=True)
    except (gdb.error, KeyboardInterrupt): break
OUT.write(f"{time.monotonic():.4f} end\n")
gdb.execute('detach')
