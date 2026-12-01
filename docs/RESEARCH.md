# Reverse-engineering notes

CompleteTweaks merges two earlier mods, **StudGrab** (stud pickup, part 1) and **StutterFix** (stutter, part 2).
Each part keeps its original notes, with paths updated to this repository's layout. All addresses are for the
**Steam** `LEGOStarWarsSaga.exe` (image base `0x400000`, fixed, so addresses in the disassembler equal addresses
in the running process). There are no symbols: names such as `FUN_0046cc30` are Ghidra's automatic names, and
every meaning below was inferred from code and from live experiments. Treat them as working hypotheses, not
ground truth. Mentions of `StudGrab` and `StutterFix` in the text below refer to the original standalone mods; their
code is now part of `src/completetweaks.c`.

Work was done on Linux (CachyOS, Proton) with the game running, and every change was checked in-game by a
human player.

## Combined memory layout

Both fixes live in the zero-filled slack at the end of `.text` (`0x7506DE`..`0x751000`) and the ranges are disjoint:

| Range | Owner | Content |
|---|---|---|
| `0x750700`..`0x750800` | StutterFix | hysteresis hook (`0x750700`, 0x44 bytes) and factor (`0x7507C0`) |
| `0x750840`..`0x750A00` | StudGrab | floor-hit hook |
| `0x750A00`..`0x750A20` | StudGrab | data (floor normal, range, mode byte, delays) |
| `0x750B00`..`0x751000` | StudGrab | mid-air hook |
| `0x751320` | StutterFix | IAT slot of `D3DXCompileShader` (outside the slack) |

Each fix only checks that its own ranges are empty before writing, so one fix's bytes can never make the other's
check fail, and the install order does not matter. `src/completetweaks.c` asserts at compile time that the
assembled code fits in these ranges. Each fix also verifies its own original bytes and is installed independently.

---

# Part 1: stud pickup (StudGrab)

How StudGrab was found and built. All addresses are for the **Steam** `LEGOStarWarsSaga.exe` (image base
`0x400000`, fixed, so addresses in the disassembler equal addresses in the running process). There are no
symbols: names such as `FUN_0046cc30` are Ghidra's automatic names, and every meaning below was inferred
from code and from live experiments. Treat them as working hypotheses, not ground truth.

Work was done on Linux (CachyOS, Proton) with the game running, and every behaviour change was checked
in-game by a human player.

## 1.1 Setup and method

1. **Decrypt the code.** SteamStub encrypts `.text` on disk. With the game running, the decrypted `.text`
   and `.rdata` were read from `/proc/<pid>/mem` and written into a copy of the exe at the same file offsets
   (`tools/studgrab/research/dump_text.py`). This is the technique documented by SagaTweaks. Reading another process'
   memory on Linux needs `sudo sysctl kernel.yama.ptrace_scope=0`, which resets at reboot.
2. **Analyse.** The dumped exe was imported into Ghidra headless (`analyzeHeadless`). The script
   `tools/studgrab/ghidra/Decomp.java` decompiles the functions containing a list of addresses. Quick checks used
   `capstone` from Python (`tools/studgrab/research/xref.py` finds code references to an address).
3. **Experiment live.** Values and code were changed in the running game through `/proc/<pid>/mem`. Writes
   to code pause the process (SIGSTOP/SIGCONT) so it never runs a half-written instruction. See
   `tools/studgrab/research/stud_mod.py`, `stud_live.py`, `poke.py`.
4. **Build.** Once the behaviour felt right, the same hook bodies were packaged into `CompleteTweaks.asi`.

Anchors: the executable calls studs **"coin"** (`PickupCoin`, `CoinsLand`, `CoinDropG`, `CoinDropS`,
`coinmagnet`, `Silver Coin`, …). String cross-references found the code within minutes.

## 1.2 Stud lifecycle in The Complete Saga

| Step | Function | Notes |
|---|---|---|
| Something breaks and drops pickups | `FUN_0046d270` | Splits the value into silver/gold/blue/purple and plays `CoinsLand`. |
| One physics stud per coin | `FUN_0046cd40` | Copies a template (`0x810210`, 0x32 dwords), fills in callbacks, calls the spawner. |
| Generic physics object spawner | `FUN_0064d270` | Pool `*0x291F664`, `*0x81020C` (64) entries of 0x220 bytes. |
| Physics update, every frame | `FUN_0064eb00` | Integrates, bounces, decides "at rest". |
| Studs created already at rest (player death) | `FUN_0046cf10` | No physics, no bounce. Not affected by the mod. |

Stud callbacks, as stored in the physics object:

| Offset | Function | When |
|---|---|---|
| `+0x1B8` | `0x46B910` | Every impact (plays the drop sound). **StudGrab hook 1.** |
| `+0x1BC` | `0x42CF20` → `FUN_0042c740(1)` | Every frame while flying (generic touch/collision check). **StudGrab hook 2.** |
| `+0x1C8` | `0x46CC30` | When it comes to rest: turns it into a lying pickup (table `game+0x50B8`, 64 × 0x2C). |
| `+0x1CC` | `0x46CB50` | When the slot is recycled. |

`+0x1C8 == 0x46CC30` is how StudGrab tells a stud apart from every other physics object, such as debris.

### "At rest" rule (`FUN_0064eb00`, around `0x64ED1F`)

On an impact whose surface normal Y (`+0xB4`) is greater than 0.5 (`0x751528`), the velocity is multiplied by
the bounce factor (`+0xEC`, 0.75). If speed² is below `0x8102E0` (0.1), the object is flagged at rest and
`+0x1C8` is called. That is why a stud can only be collected after it stops bouncing.

Useful physics object fields: `+0x30/34/38` position, `+0x80/84/88` velocity, `+0xE4` radius (≈ 0.045 for
studs, derived from the spawn code, not measured live), `+0xFC` age (seconds), `+0x108` type flags, `+0x13E` pickup type, `+0x144` state (bit 0 alive,
bit 1 at rest).

### Lying stud pickup reach (`FUN_00570130`)

A lying stud is collected when its position is inside the player's box expanded by
`radius[type] × *0x950F60` (scale, 1.0). The radius is read from the type table `**0x8033B0`, stride 0x38,
field `+0x30`. It is filled in at start-up: in the file it is 0.

### Players

- Player pointers: `*0x93D7F0` (P1), `*0x93D7F4` (P2). Character list: `*0x93D504`, `*0x93D500` entries,
  stride 0x10D8.
- Collision box: min `+0x178/17C/180`, max `+0x184/188/18C` (about 0.2 × 0.42 × 0.2 for a minifigure).
- `+0x1FC`: bit 0 active, bit 0x80 human player, bit 0x1000 can interact. The game's own pickup check
  requires all three.
- `+0x28B`: **2 while dead or respawning**, 0 otherwise (found by logging the fields while dying:
  `tools/studgrab/research/watch_player.py`).

## 1.3 Experiments, in order

1. **Raise the global rest threshold** (`0x8102E0`: 0.1 → 1000). Studs became collectable at the first
   floor contact and it felt right, but all debris also stopped bouncing early.
2. **Stud-only rest threshold.** A code cave at `0x64ED84` used a separate value when `+0x1C8 == 0x46CC30`.
   Debris was fixed. But the stud animation was visibly cut short at any value that felt responsive. The
   threshold is effectively a speed (√value: original ≈ 0.3), and values from 0.5 to 31.6 were tried. The
   author rejected the approach: the goal is to keep the natural bounce and only change *when* the stud can
   be collected. (`tools/studgrab/research/stud_live.py`)
3. **Mid-air rule.** `FUN_0042c740` already lets a stud be collected while bouncing after
   `0.75 + (index mod 11) × 0.05` s (doubles at `0x751AC0` and `0x7517C0`), but only for character types with
   bit `0x2000` in `(*(char+0x54))+4`. Human players do not have it. Setting it did **not** enable the
   pickup, and it made the character slide on the floor, so the flag means something else as well. Reverted.
   (`tools/studgrab/research/airflag.py`; the first attempt was inconclusive because the player switched characters.)
4. **Collect on floor hit (kept).** A hook on the bounce callback `0x46B910`: floor hit + player in reach →
   call the rest callback `0x46CC30`. It worked, but some studs ended up lying still without being
   collected. That happened in two cases:
   - when the player was dead or respawning: the box is still there, but the player cannot collect;
   - when the stud was in our range but outside the game's own lying-pickup range (smaller for blue/purple).
5. **Final version.** The player must be able to collect (`+0x1FC & 0x1081 == 0x1081` and `+0x28B == 0`).
   Studs are collected directly with the game's own sequence, copied from `FUN_0042c740`:
   ```
   FUN_0046c610(type, buf)                                          ; pickup info for this stud type
   FUN_0046b1d0(*0x802C54, &stud.pos, buf[0x25], buf[0x16], player, 1) ; award, effect, sound
   FUN_0064ac90(stud, 2)                                            ; remove the physics object
   ```
   An optional per-frame hook (`0x42CF20`) does the same in mid-air. `StudGrabMode` grades between the
   modes with an age delay. The range default (0.4 + 0.045) was picked by the author in-game.

## 1.4 Comparison with LEGO Star Wars II

LSW II (a 1.0 executable whose code is not encrypted on disk) was analysed with Ghidra (needs
`GHIDRA_HEADLESS_MAXMEM=8G`, the default 2 GB runs out of memory) and capstone, and read live under Wine.

| | LSW II | TCS |
|---|---|---|
| Stud spawn template | `0x64F808` | `0x810210` |
| Template radius / gravity / bounce | 0.1 / −5 / 0.75 | 0.1 / −5 / 0.75 |
| Spawner | `0x4ED550` | `0x64D270` |
| Bounce callback | `0x4B8890` | `0x46B910` |
| Rest callback | `0x4BAB20` | `0x46CC30` |
| Rest compare: speed² < | `0x64F8DC` = 0.1 (`0x4EE8F6`) | `0x8102E0` = 0.1 (`0x64ED84`) |
| Floor normal Y > | 0.5 | 0.5 |
| Type table | `0x64E318`, stride 0x34, name inline | `**0x8033B0`, stride 0x38, name pointer |
| Lying reach silver / gold / blue / purple | 0.45 / 0.45 / 0.27 / 0 | 0.45 / 0.45 / 0.27 / 0.27 |
| Mid-air pickup | `FUN_00438ef0`: age > 0.75 + (i mod 11)·0.05 | `FUN_0042c740`: same constants |

The Complete Saga inherited this code and data from LSW II. In play, LSW II still feels snappier: studs are
picked up about when they land. The cause was not found. Candidates for whoever continues:
- the conditions in front of the mid-air rule (the character-type flag `0x2000` at `(*(char+0x54))+4` in TCS,
  `(*(char+0x64))+4` in LSW II). Comparing which character types have it in each game is a good first step;
- differences in the player collision box size or in how often the per-frame callback runs;
- a different path in LSW II's rest callback (`0x4BAB20` builds a 0x34-byte pickup record with extra
  fields, TCS uses a 0x2C one).

## 1.5 Patch layout

| Address | Size | Content |
|---|---|---|
| `0x46B910` | 9 | `jmp 0x750840` + 4 NOPs (original: `51 d9 ee d8 1d 64 93 87 00`) |
| `0x42CF20` | 5 | `jmp 0x750B00` (original: `57 8b 7c 24 08`) |
| `0x750840` | ~0x184 | floor-hit hook (`asm/studgrab/grab.s`) |
| `0x750A00` | 0x14 | data: 0.5, range, mode byte, floor delay, air delay |
| `0x750B00` | ~0x170 | mid-air hook (`asm/studgrab/touch.s`) |

`0x7506DE`–`0x751000` is the zero-filled slack at the end of `.text`, mapped executable. CompleteTweaks checks that the StudGrab ranges are still all zeros before writing. Both hooks run the displaced original instructions and jump back, so the
game's own behaviour continues whenever the mod does not collect.

## 1.6 Tools in this repository

| File | Purpose |
|---|---|
| `tools/studgrab/research/dump_text.py PID EXE OUT` | Copy decrypted code from the running game into an analysable exe. |
| `tools/studgrab/research/xref.py EXE ADDR…` | List code references to an address. |
| `tools/studgrab/ghidra/Decomp.java` | Headless Ghidra post-script: decompile the functions containing given addresses. |
| `tools/studgrab/research/stud_mod.py PID apply <mode> <range> \| level x \| margin m \| revert \| status` | Apply or tune the StudGrab hooks live, without restarting (uses `build/*.bin`). |
| `tools/studgrab/research/stud_live.py` | Experiment 2 (stud-only rest threshold). Kept for reference. |
| `tools/studgrab/research/airflag.py` | Experiment 3 (character flag). **Breaks movement**, reference only. |
| `tools/studgrab/research/poke.py PID ADDR FLOAT` | Write one float in the running game. |
| `tools/studgrab/research/watch_player.py PID` | Log player state fields for 90 s (used to find the "dead" flag). |

Ghidra example:

```sh
analyzeHeadless proj lswtcs -import LEGOStarWarsSaga_unp.exe \
  -scriptPath tools/studgrab/ghidra -postScript Decomp.java decomp 0x46cc30 0x64eb00
```

Never commit game executables or dumps. Each person has to dump their own copy.

---

# Part 2: stutter (StutterFix)

How StutterFix was found and built. All addresses are for the **Steam** `LEGOStarWarsSaga.exe` (image base
`0x400000`, fixed). There are no symbols: names such as `FUN_005606d0` are Ghidra's automatic names, and every
meaning below was inferred from code and from live experiments. Treat them as working hypotheses.

Work was done on Linux (CachyOS, Proton, DXVK) with the game running, and every change was checked in-game by a
human player. The author reports the same stutter on Windows and on HDD, SSD and M.2 drives.

## 2.1 The symptom

Episode I chapter 2 (Naboo, "Gungan" level files), where the high-jump character pulls the pillars down:
constant hitches every time you are in that area, at any frame rate except 30. Later, in a swamp area: about
half a second of choppy motion when you walk through. GPU load stays low (about 22 % in the DXVK HUD), draw
calls barely change (191 → 196), and `RenderScale=0.5` (SagaTweaks) changes nothing.

## 2.2 Method, in order (including dead ends)

The decrypted code was dumped from `/proc/<pid>/mem` into a copy of the exe (`tools/stutterfix/research/dump_text.py`,
needs `sudo sysctl kernel.yama.ptrace_scope=0`) and analysed with Ghidra headless (`tools/stutterfix/ghidra/Decomp.java`)
and capstone (`tools/stutterfix/research/xref.py`).

1. **`perf record -k mono -F 1999 -p <pid>`** at the pillars: the main thread never computes more than 20 ms in
   a row, but a game worker thread goes from 0 % to about 57 % CPU exactly in the stutter zone, inside the
   engine's decompressor (`0x4f5d00` bit reader, `0x4f9820`, `0x4fa320`). Something is being loaded.
2. **File trace** (`tools/stutterfix/research/vfs_trace.py`, gdb with non-stopping breakpoints on the engine's file
   functions found in the SagaTweaks source: open `0x4FA3F0`, read `0x4FD5D0`, size `0x4FA690`, WAV
   `0x69A460`). Notes: Wine uses `SIGUSR1` internally, so gdb must `handle SIGUSR1 nostop noprint pass`, or it
   stops and detaches at once. Breakpoints only fire while the game runs in the foreground.
   - Away from the pillars: no file activity. At the pillars: 20–36 calls/s, the same 32 files of the sections
     **Gungan_A** and **Gungan_C** (`.txt`, `_pc.gsc`, `.ter`, `.rtl`, `ai\ai.pak`, `.git`, `.gra`, cutscene
     texts...) over and over, alternating A, C, A, C about every 0.5 s.
3. **Caller trace** (same script, stack scan of 96 dwords for addresses in `.text`): every open comes from the
   background loader thread, inside the section loader `FUN_0048ce00`.
4. Reading the code (section 2.3 below) explained the ping-pong. **Fix 1** was written and tried live
   (`tools/stutterfix/research/hyst_live.py`). The pillar stutter was gone.
5. **Remaining hitches.** A frame-time log was added: a breakpoint on `FUN_0064eb00` (physics update, runs once
   per frame) writes a timestamp. `FUN_005606d0` is **not** a good per-frame probe. The log showed two things:
   - a single 21 ms frame while the **main thread** opens `Gungan_C.anm` (on-demand load, once per level load;
     not fixed, it is one frame);
   - about 0.5 s of 22 ms frames (~45 fps) every time a section preloads (`Gungan_E` at the swamp). During it,
     `perf` shows the main thread using **less** CPU than usual (22 % vs 40 %), so it was waiting, not working.
6. **Dead end:** sampling `/proc/<pid>/task/<tid>/syscall` and scanning the stack at the reported SP. Under Wine
   a thread in a syscall runs on its Unix-side stack, so the "return addresses" found there were stale junk and
   pointed at the wrong code. The syscall number was still useful: the main thread was in `pselect6` (Wine's
   `Sleep`) 81 % of the time during a preload, against 61 % normally.
7. **Wait trace** (`tools/stutterfix/research/sleep_trace.py`, gdb breakpoints on ntdll `NtDelayExecution`,
   `NtWaitForSingleObject` and `NtWaitForMultipleObjects`, main thread only; here the PE stack is valid). During
   every preload, the main thread calls `Sleep(20)` once per frame from `FUN_004ff0c0`. **Fix 2** was tried live
   and the swamp became smooth.

## 2.3 How section preloading works

| Item | Address | Notes |
|---|---|---|
| Per-frame preload check | `FUN_005606d0` | Picks the nearest exit, starts or aborts a preload. |
| Exit list of the current level | `level+0x4698`, count `level+0x469C` | Stride `0x128`. Target level id at `+0xF0` (or `+0xF2`), position data at `+0xD4`. |
| Distance to an exit | `FUN_005b3c50` | Returns a float, compared with a running minimum. |
| Nearest exit's level | `[0x802C5C]` | `-1` if none. |
| Preload in progress | `[0x93D84C]` | Level id being loaded, `-1` when idle. |
| Abort flag | `[0x93D840]` | Checked between every step of `FUN_0048ce00`. |
| Loader thread body | `FUN_00560630` | Calls the section loader `FUN_0048ce00`, then sets `[0x93D84C] = -1`. |
| Preload buffers | `0x93D858`, `0x942A04` | Two level buffers: one is the current section, the other the preloaded one. |
| Preloaded level id | `FUN_0055f500(current)` | Returns the other buffer's level id (`+0x11C`) if loaded, else `-1`. |

`FUN_005606d0` in short:
1. For every exit that does not lead to the current section, compute the distance; keep the minimum.
2. If no preload runs and the nearest exit's section is not the preloaded one: start the loader thread for it.
3. If a preload runs and the nearest exit changed: set the abort flag.

With one spare buffer, two exits at about the same distance mean endless reloads.

**Fix 1** hooks the distance result (`0x56084A`, 7 bytes `d9 44 24 20 83 c4 0c`: `fld [esp+0x20]; add esp,0xc`)
and multiplies the distance of the exit whose level equals `[0x93D84C]` or `FUN_0055f500(edi)` by
`HYST_FACTOR` (0.5). Code: `asm/stutterfix/hyst.s`, placed at `0x750700`, factor at `0x7507C0`.

## 2.4 The frame function and the preload sleep

`FUN_004fd050` is the end-of-frame timing function. It measures the frame time, sleeps to cap the frame rate
(`Sleep` at `0x4fd316`; SagaTweaks replaces the target values), and then:

```c
DAT_008004e4 = 20;
if (frame_time / (1.0 / target_fps) >= threshold)   /* slow frame */
    DAT_008004e4 = 1;
FUN_004ff0c0(DAT_008004e4);
```

```
FUN_004ff0c0(ms):
0x4ff0c0  mov eax,[0x91f1b4]      ; loader thread handle
          test eax,eax / je ret
          cmp [0x921230],0 / jne sleep
          push 0 / push eax / call 0x547580   ; still running? (wait with timeout 0)
          test eax,eax / je ret
0x4ff0e1  mov eax,[esp+4]         ; ms            <- Fix 2 replaces this with xor eax,eax
          push eax
          call [0x7510ac]         ; Sleep
0x4ff0ec  ret
```

So while the loader thread runs, every fast frame gets an extra 20 ms sleep: about 8 ms of work plus 20 ms gives
the observed 22 ms frames. A frame at 30 fps is already slow, so the game only sleeps 1 ms, which is why
`MaxFPS=30` felt smooth. This sleep also turned the pillar ping-pong into constant hitches.

Other waits seen on the main thread, for reference: `Sleep(1)` from `0x6dab75` (normal), `Sleep(0–7 ms)` from
`0x4f3c41` ← `0x4fd318` (the frame-rate cap).

## 2.5 The first-time hitches: run-time shader compilation

With fixes 1 and 2, the author still saw a hard hitch in two spots (a second pillar and a swamp), but only the
first time after starting the game: restarting the level did not bring them back, restarting the game did.

1. **Frame trace + file trace** (`tools/stutterfix/research/full_trace.py`): one frame of 247 ms and one of 295 ms, each in
   the middle of a section preload, while the loader reads the scene file (`*_pc.gsc`). The `.anm` load on the
   main thread caused no slow frame, so it is not the cause.
2. **perf**: during those frames the main thread has **zero** samples (fully blocked) while the loader runs at
   100 %. DXVK's shader threads are busy too, but they are not what blocks the main thread.
3. **Dead end:** breakpoints on ntdll `NtWaitForAlertByThreadId`, `NtWaitForKeyedEvent` and `RtlWaitOnAddress`
   caught nothing. Wine waits for contended critical sections through an internal fast path, not through these
   exports.
4. **Windows stack of the blocked main thread, without stopping the game** (`tools/stutterfix/research/find_tebs.py`,
   `pestack.py`, `record_pestack.sh`): `find_tebs.py` finds every TEB by its shape (`Self` at +0x18 points to
   itself, `StackBase` > `StackLimit`, same PEB) and so the PE stack range of every thread. While the main thread
   sits in a syscall, its Unix-side stack holds a saved pointer into its PE stack; `pestack.py` takes the lowest
   such pointer and lists the return addresses above it. Validated on a known wait (the frame limiter) first.
   During both hitches the main thread was in `FUN_004fd050` → `FUN_006df300` → `FUN_004ffaa0` →
   `EnterCriticalSection`.
5. **The lock.** `FUN_004ffaa0(id)` enters critical section `0x91EF70 + id*0x18` (ids 1–12); `FUN_004ffac0(id)`
   leaves it. The id at `[0x297AE20]` is the engine's **render lock**: `FUN_006df300` / `FUN_006df310` take and
   release it, the main thread holds it for each frame (`0x4FD0F6` … `0x4FD198`), and the loader takes it around
   device work (e.g. `FUN_006df940`, the loader's first call, sets render states under it).
6. **What the loader does while holding it.** 75 % of the loader samples during the hitches are in an anonymous
   executable region that turned out to be `d3dx9_35.dll` (Microsoft D3DX). The game imports
   `D3DXCompileShader`, and `FUN_00743da0` compiles `vertexProgram` / `fragmentProgram` HLSL from source
   (profiles `vs_1_1` … `vs_3_0`, `ps_1_1` … `ps_3_0`) the first time each material is needed, then keeps the
   result for the session. That is why the hitches happen once per session and in cutscenes too.

**Fix 3.** Compiling HLSL to bytecode never touches the device, so the lock does not need to be held for it.
The import slot `0x751320` (`D3DXCompileShader`) is redirected to `CachedCompileShader` in the `.asi`:
- if the calling thread owns the render lock, it leaves it `RecursionCount` times, compiles, and enters it
  again the same number of times;
- the bytecode is stored in `CompleteTweaks-cache\<64-bit FNV-1a of source, defines, entry point, profile,
  flags>.bin` (header: magic, source length, size) and returned from there next time through
  `D3DXCreateBuffer` and `D3DXGetShaderConstantTable`. Calls with an include handler are not cached.
- every compile is written to `CompleteTweaks.log` with its time and whether the lock was released.

Result, fresh game start with an empty cache, Episode I chapter 2 plus story-mode cutscenes: 398 shaders
compiled, all 398 with the render lock released, 3.4 s of compiling in total (median 6.5 ms, longest 730 ms),
128 repeated compiles served from the cache, 1.6 MB of cache. The author saw no stutter at all, including in
cutscenes that used to stutter.

## 2.6 What is still there

- The main thread could still compile a shader itself, or the loader could hold the render lock for other slow
  work. Neither was seen in the traces.
- Only Episode I chapter 2 and some story-mode cutscenes were tested in detail. The fixes act on engine systems
  (preload, frame sleep, shader compilation), not on a level, so the rest of the game should benefit.

## 2.7 Patch layout

| Address | Size | Content |
|---|---|---|
| `0x56084A` | 7 | `jmp 0x750700` + 2 NOPs (original `d9 44 24 20 83 c4 0c`) |
| `0x750700` | 0x44 | preload hysteresis hook (`asm/stutterfix/hyst.s`) |
| `0x7507C0` | 4 | float `HYST_FACTOR` (0.5) |
| `0x4FF0E1` | 4 | `31 c0 90 90` (Sleep 0), original `8b 44 24 04` |
| `0x751320` | 4 | import slot `D3DXCompileShader` → `CachedCompileShader` in the `.asi` (checked to hold the real export first) |

`0x7506DE`–`0x751000` is zero-filled slack at the end of `.text`. StudGrab uses `0x750840`–`0x751000` and checks
that range is empty, so StutterFix stays below `0x750800`. StutterFix checks its own range is empty before
writing.

## 2.8 Tools in this repository

| File | Purpose |
|---|---|
| `tools/stutterfix/research/dump_text.py PID EXE OUT` | Copy decrypted code from the running game into an analysable exe. |
| `tools/stutterfix/research/xref.py EXE ADDR…` | List code references to an address (heuristic). |
| `tools/stutterfix/research/vfs_trace.py` | gdb script: log every file the game opens, with caller and thread (`TRACE_SECS`, `TRACE_MAX`, `TRACE_FRAMES=1` for frame timestamps). |
| `tools/stutterfix/research/sleep_trace.py` | gdb script: log every main-thread wait with timeout, caller and preload state, plus frame timestamps. |
| `tools/stutterfix/research/full_trace.py` | gdb script: frame timestamps, VFS calls with callers, main-thread waits and lock waits, in one trace. |
| `tools/stutterfix/research/find_tebs.py PID` | List every thread's TEB and Windows stack range, without stopping the game. |
| `tools/stutterfix/research/pestack.py PID TID LO HI SECS OUT` | Sample the Windows call stack of a blocked thread from outside (no ptrace). |
| `tools/stutterfix/research/record_pestack.sh [secs]` | Run `pestack.py` on the main thread plus `perf`, finding the stack range automatically. |
| `tools/stutterfix/research/hyst_live.py PID apply [f] \| factor f \| revert \| status` | Apply or tune Fix 1 in the running game, without restarting (uses `build/hyst.bin`). |
| `tools/stutterfix/ghidra/Decomp.java` | Headless Ghidra post-script: decompile the functions containing given addresses. |

Example:

```sh
sudo sysctl kernel.yama.ptrace_scope=0
TRACE_SECS=60 TRACE_FRAMES=1 TRACE_OUT=opens.log gdb -p <pid> -batch -x tools/stutterfix/research/vfs_trace.py
```

The game must stay in the foreground while tracing. If the trace does not end on its own (the game is idle and
no breakpoint fires), send `kill -INT` to gdb; it then detaches cleanly. gdb adds a small pause at every
breakpoint, and once, after about a minute of heavy tracing, the game crashed, so keep traces short.

Never commit game executables or dumps. Each person has to dump their own copy.
