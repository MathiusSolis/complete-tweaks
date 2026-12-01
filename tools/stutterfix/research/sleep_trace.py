# gdb -p <pid> -batch -x sleep_trace.py
# env: MAIN_LWP (main thread id, usually the pid), NT_DELAY / NT_WAIT1 / NT_WAITN (addresses of ntdll
#      NtDelayExecution / NtWaitForSingleObject / NtWaitForMultipleObjects in the running game, read from
#      the export table of the mapped ntdll.dll), TRACE_SECS, TRACE_OUT
# Logs every wait the main thread makes (NtDelayExecution = Sleep, NtWaitForSingle/MultipleObjects) with its
# timeout, whether a section preload is running ([0x93d84c] != -1) and the code addresses on the PE stack
# (exe, SagaTweaks, d3d9). Also logs a timestamp per frame (0x64eb00) for frame times.
import gdb, os, signal, struct, time
OUT = open(os.environ.get('TRACE_OUT', 'sleeps.log'), 'w', buffering=1)
SECS = float(os.environ.get('TRACE_SECS', '60')); MAIN = int(os.environ['MAIN_LWP'])
inf = gdb.selected_inferior()
CODE = []
for l in open(f'/proc/{inf.pid}/maps'):
    p = l.split()
    if len(p) >= 6 and 'x' in p[1]:
        n = p[-1].lower()
        tagn = 'exe' if n.endswith('legostarwarssaga.exe') else 'st' if n.endswith('sagatweaks.asi') else 'd3d9' if n.endswith('d3d9.dll') else None
        if tagn:
            lo, hi = (int(x, 16) for x in p[0].split('-'))
            if tagn == 'exe': lo, hi = max(lo, 0x401000), min(hi, 0x751000)
            if lo < hi: CODE.append((lo, hi, tagn))
def rd(a, n): return bytes(inf.read_memory(a, n))
def u32(a): return struct.unpack('<I', rd(a, 4))[0]
def tag(w):
    for lo, hi, n in CODE:
        if lo <= w < hi: return n
class W(gdb.Breakpoint):
    def __init__(self, addr, label, tmo_arg):
        super().__init__(f'*{addr:#x}', internal=True); self.label, self.tmo_arg = label, tmo_arg
    def stop(self):
        if gdb.selected_thread().ptid[1] != MAIN: return time.monotonic() > DEADLINE
        esp = int(gdb.parse_and_eval('$esp')) & 0xffffffff
        try:
            tp = u32(esp + self.tmo_arg)
            tmo = 'inf' if tp == 0 else f"{-struct.unpack('<q', rd(tp, 8))[0] / 1e4:.2f}ms"
        except gdb.MemoryError:
            tmo = '?'
        stk = rd(esp, 0x400); fr = []
        for i in range(0, len(stk), 4):
            w = struct.unpack('<I', stk[i:i + 4])[0]; n = tag(w)
            if n: fr.append(f'{n}:{w:x}')
            if len(fr) >= 8: break
        pre = struct.unpack('<i', rd(0x93d84c, 4))[0]
        OUT.write(f"{time.monotonic():.4f} {self.label} {tmo} pre={pre} {','.join(fr)}\n")
        return time.monotonic() > DEADLINE
class F(gdb.Breakpoint):
    def __init__(self): super().__init__('*0x64eb00', internal=True)
    def stop(self):
        OUT.write(f"{time.monotonic():.4f} F\n"); return time.monotonic() > DEADLINE
W(int(os.environ['NT_DELAY'], 16), 'delay', 8)      # NtDelayExecution(alertable, timeout*)
W(int(os.environ['NT_WAIT1'], 16), 'wait1', 12)     # NtWaitForSingleObject(h, alertable, timeout*)
W(int(os.environ['NT_WAITN'], 16), 'waitN', 20)     # NtWaitForMultipleObjects(n, h*, type, alertable, timeout*)
F()
for sig in ('SIGUSR1','SIGUSR2','SIGSEGV','SIGILL','SIGBUS','SIGFPE','SIGALRM','SIGIO','SIGPIPE','SIGCHLD','SIGQUIT','SIGTERM','SIGPWR','SIGXCPU','SIGWINCH'):
    gdb.execute(f'handle {sig} nostop noprint pass', to_string=True)
gdb.execute('handle SIGINT stop noprint nopass', to_string=True)
DEADLINE = time.monotonic() + SECS
OUT.write(f"{time.monotonic():.4f} start\n")
while time.monotonic() <= DEADLINE:
    try: gdb.execute('continue', to_string=True)
    except (gdb.error, KeyboardInterrupt): break
OUT.write(f"{time.monotonic():.4f} end\n")
gdb.execute('detach')
