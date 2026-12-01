# gdb -p <pid> -batch -x vfs_trace.py   (env TRACE_SECS=70 TRACE_OUT=opens.log)
# Logs every file the game asks its VFS for (open / read / size / WAV), with CLOCK_MONOTONIC timestamps.
import gdb, os, signal, time, threading
OUT = open(os.environ.get('TRACE_OUT', 'opens.log'), 'w', buffering=1)
SECS = float(os.environ.get('TRACE_SECS', '70'))
MAX_HITS = int(os.environ.get('TRACE_MAX', '150'))   # detach early once this many calls are logged
HITS = 0
inf = gdb.selected_inferior()
def cstr(addr):
    try:
        return bytes(inf.read_memory(addr, 160)).split(b'\0')[0].decode('latin1')
    except gdb.MemoryError:
        return '?'
class VfsBreak(gdb.Breakpoint):
    def __init__(self, addr, label, argoff):
        super().__init__(f'*{addr:#x}', internal=True); self.label, self.argoff = label, argoff
    def stop(self):
        esp = int(gdb.parse_and_eval('$esp')) & 0xffffffff
        ptr = int.from_bytes(bytes(inf.read_memory(esp + self.argoff, 4)), 'little')
        global HITS
        HITS += 1
        # Caller info: thread id, return address, and code addresses found higher on the stack
        # (no frame pointers / symbols, so scan 96 dwords for values inside .text).
        stk = bytes(inf.read_memory(esp, 96 * 4))
        words = [int.from_bytes(stk[i:i + 4], 'little') for i in range(0, len(stk), 4)]
        ret = words[0]
        chain = [f'{w:x}' for w in words[1:] if 0x401000 <= w < 0x751000][:12]
        lwp = gdb.selected_thread().ptid[1]
        OUT.write(f"{time.monotonic():.4f} {self.label} {cstr(ptr)} | lwp={lwp} ret={ret:x} stack={','.join(chain)}\n")
        return time.monotonic() > DEADLINE or HITS >= MAX_HITS
for a, l, o in ((0x4FA3F0, 'open', 4), (0x4FD5D0, 'read', 4), (0x4FA690, 'size', 4), (0x69A460, 'wav', 8)):
    VfsBreak(a, l, o)
class FrameBreak(gdb.Breakpoint):
    # Default FUN_0064eb00 (physics update) runs once per game frame: log only a timestamp -> frame times.
    def __init__(self):
        super().__init__(f"*{int(os.environ.get('TRACE_FRAME_ADDR', '0x64eb00'), 16):#x}", internal=True)
    def stop(self):
        OUT.write(f"{time.monotonic():.4f} F\n")
        return time.monotonic() > DEADLINE
if os.environ.get('TRACE_FRAMES') == '1':
    FrameBreak()
# Wine uses SIGUSR1/SIGUSR2/SIGSEGV etc. internally: pass them through without stopping.
for sig in ('SIGUSR1','SIGUSR2','SIGSEGV','SIGILL','SIGBUS','SIGFPE','SIGALRM','SIGIO','SIGPIPE','SIGCHLD','SIGQUIT','SIGTERM','SIGPWR','SIGXCPU','SIGWINCH'):
    gdb.execute(f'handle {sig} nostop noprint pass', to_string=True)
gdb.execute('handle SIGINT stop noprint nopass', to_string=True)
DEADLINE = time.monotonic() + SECS
OUT.write(f"{time.monotonic():.4f} start\n")
# Fallback if no breakpoint fires after the deadline: run as  gdb ... & sleep N; kill -INT <gdb pid>
while time.monotonic() <= DEADLINE and HITS < MAX_HITS:
    try:
        gdb.execute('continue', to_string=True)
    except (gdb.error, KeyboardInterrupt):
        break
OUT.write(f"{time.monotonic():.4f} end\n")
gdb.execute('detach')
