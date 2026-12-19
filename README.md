# complete-tweaks

> **Made with AI.** All the technical work in this repository was done by Claude, Anthropic's AI assistant: the
> reverse engineering, the code and the documentation. We worked on the live game together: I tested every step and
> decided how it had to turn out, and the result is what I was after. I did not review the code in detail; I am a
> programmer, but not a specialist in low-level/x86 or game modding. That is why I left everything needed to check,
> rebuild or improve the work here, in case someone with that experience wants to review it or take it further. See
> [docs/RESEARCH.md](docs/RESEARCH.md).

**English** · [Español](README.es.md)

**complete-tweaks** is a small mod for **LEGO Star Wars: The Complete Saga** (PC, Steam) that bundles four fixes in
one `.asi`:

- **Stud pickup:** your character picks up studs **as soon as they land where you stand**, the way LEGO Star Wars
  II and later LEGO games feel, instead of waiting for every stud to finish bouncing.
- **Three stutter fixes:** they remove the hitches the game causes while it preloads the next part of a level in the
  background and while it compiles shaders during play.

## What it fixes

### Stud pickup

In The Complete Saga, a stud that pops out of a broken object is a physics object. The game only turns it
into something you can collect once it has **completely stopped bouncing**. If you are already standing
there, you still have to wait.

Each time a stud **hits the floor**, the mod checks whether a player who is able to collect (alive, not respawning)
is within reach. If so, the stud is collected right there, with the game's own collection routine: counter,
flying-to-HUD effect and sound. If not, the stud keeps bouncing normally.

- The stud bounce animation, gravity, rest behaviour and debris are left exactly as the game draws them. Only the
  moment a stud becomes collectable changes.
- Works for both players.
- Studs dropped when your character dies are created already lying on the floor; they are not affected.
- Optional: also collect studs in mid-air (see `StudGrabMode`).

It is an approximation tuned by feel, not identical to LEGO Star Wars II; the comparison is in
[docs/RESEARCH.md](docs/RESEARCH.md) (part 1).

### Stuttering

> [!NOTE]
> **The hitches have nothing to do with the frame rate itself**, but with how the game works inside: it loads, waits
> and prepares the shaders in a way that stops drawing. That is what the mod fixes. Whether you play at 60, 200 or 400
> fps, they happen just the same; only that the higher the rate, the more you notice them.
>
> Tested between 60 and 120 fps. At higher rates it should work just the same, as long as the game supports them: that
> depends on the game and not on these fixes.

Each level is split into sections. While you play, the game loads the section behind the nearest exit in a
background thread, so that walking into it is instant. Three things in that system cause visible stutter, on
Windows and on Linux alike, and regardless of disk speed:

#### Hitches from repeated preloading

Constant hitches while you stay in one area, every time you go there. Example: Episode I chapter 2, where the
high-jump character pulls the pillars down.

The game only has room for one preloaded section. When two exits are about equally far, the "nearest" one keeps flipping,
and the game loads section A, throws it away, loads C, throws it away... about twice a second, nonstop.

**With complete-tweaks:** the section that is already preloaded is kept until another exit is clearly closer
(hysteresis).

#### Hitches from shader compilation

A hard hitch of 100-700 ms the first time a new material, effect or cutscene appears in a session: in the middle of
levels, in cutscenes, after loads. Gone after a restart of the level, back after a restart of the game.

The engine compiles its shaders from HLSL source at run time with `D3DXCompileShader`, on the loader thread, **while
holding the engine's render lock**. The main thread needs that lock to draw a frame, so it waits until the compile is
done.

**With complete-tweaks:** the render lock is released while a shader compiles (compiling never touches the graphics
device) and taken back afterwards, so the game keeps drawing. Compiled shaders are also kept in `CompleteTweaks-cache`
next to the game, so later loads skip the compiler.

#### Choppy motion during the preload

About half a second of choppy motion whenever a section preloads (example: the swamp later in the same chapter).

While the loader works, the main thread sleeps 20 ms every frame, to leave the CPU to the loader. That was sensible
for 2007 single-core CPUs; today it caps the game at about 45 fps. At 30 fps the game only sleeps 1 ms, which is why
capping to 30 fps "fixed" it.

**With complete-tweaks:** the main thread only yields instead of sleeping. The loader runs on another core anyway.

#### Results

Tested in Episode I chapter 2 and in story-mode cutscenes, at 120 fps, from a fresh start of the game with an empty
shader cache: no stutter left. In that session the game compiled 398 shaders (3.4 s of compiling in total, the longest
730 ms), all of them without blocking the frame.

## Coming later

- A **camera field-of-view (FOV)** setting. On very wide screens the game can feel zoomed in; the FOV setting
  pulls the camera back a little so you see more around you.

## Store versions

The goal is for it to work with both the **Steam** and the **GOG** versions. For now it has only been tested with the
Steam one. The GOG version usually ships the same game without Steam's protection, but its executable is not
necessarily identical, so that is still to be checked. If the mod does not recognise the executable, it changes
nothing and says so in the log.

For any other version, the code is open: the addresses and how each one was found are in
[docs/RESEARCH.md](docs/RESEARCH.md), so it can be adapted, by hand or with the help of an AI.

**Pending:** make the mod find the code it fixes by its shape (its byte "fingerprint") instead of using fixed
positions in the executable, so it works with other builds of the game, such as GOG's, without being adapted. It is
already done in [indy-adventures-tweaks](https://github.com/MathiusSolis/indy-adventures-tweaks).

## Installation

There are no releases to download yet, so for now you have to build it from source (see
[Building from source](#building-from-source)). Ready-to-use releases are planned.

Requirements:
- The **Steam** version of LEGO Star Wars: The Complete Saga. Other versions are detected and left alone.
- An ASI loader, for example [Ultimate ASI Loader](https://github.com/ThirteenAG/Ultimate-ASI-Loader):
  `dinput8.dll` (Win32 build) in the game folder. If you already use
  [SagaTweaks](https://github.com/rootBrz/SagaTweaks), you already have it.

Steps:
1. Build `CompleteTweaks.asi` and `CompleteTweaks.ini` (see [Building from source](#building-from-source)).
2. Copy both into the game folder, next to `LEGOStarWarsSaga.exe`.
3. **Linux / Steam Deck (Proton):** Wine only loads a native `dinput8.dll` if you tell it to. Add this to the
   game's Launch Options in Steam:
   ```
   WINEDLLOVERRIDES="dinput8=n,b" %command%
   ```
4. Start the game. `CompleteTweaks.log` shows up next to the `.asi`. It should show one `Installed: ...` line per
   fix, for example:
   ```
   CompleteTweaks 1.0
   Installed: StudGrabMode 1.00 (floor delay 0.00 s, air off 0.00 s), StudGrabRange 0.40
   Installed: preload hysteresis (0.50) on, preload yield (Sleep 0) on, shader cache on
   ```
   Each shader the game compiles is listed there too.

To uninstall, delete `CompleteTweaks.asi` (and, if you like, the `CompleteTweaks-cache` folder; it is only an
optimisation and is rebuilt automatically). Works together with SagaTweaks (they patch different addresses).

## Settings (`CompleteTweaks.ini`)

Only the stud pickup has options, and they live in the **`[StudGrab]`** section (that is just the name of the
section). The stutter fixes have no options: they are on whenever the `.asi` is installed.

```ini
[StudGrab]
StudGrabMode  = 1.0
StudGrabRange = 0.4
```

### `StudGrabMode`: when a stud can be collected (any value from 0 to 2)

| Value | Behaviour |
|---|---|
| `0` | Original game: only after the stud stops bouncing. The stud pickup is not patched (the stutter fixes still are). |
| `0`-`1` | On a floor hit, but only after the stud has flown for (1 - value) x 1.5 s. |
| **`1`** (default) | On any floor hit while you are in reach. |
| `1`-`2` | Also in mid-air, after (2 - value) x 1.5 s. `1.5` gives 0.75 s, the same delay as LEGO Star Wars II's mid-air rule. |
| `2` | The moment your character touches it, in mid-air or on the floor. |

### `StudGrabRange`: reach around your character (game units)

The extra distance around the player's collision box within which a stud is collected. The default `0.4`,
plus the stud's own radius (0.045), gives about **0.445**. That is practically the reach the game itself uses
for silver and gold studs lying on the floor (0.45).

### Values used by the stutter fixes

They use fixed values, chosen and tested in-game:
- **Hysteresis factor 0.5**: the game switches its preload only when another exit is at least twice as close.
- **Sleep 0 ms** while a section preloads (the original game sleeps 20 ms per frame).

To change them, edit `HYST_FACTOR` or the yield bytes in `src/completetweaks.c` and rebuild.

## Building from source

On Arch / CachyOS:

```sh
sudo pacman -S mingw-w64-gcc python
make          # builds CompleteTweaks.asi
make dist     # dist/CompleteTweaks-1.0.zip: CompleteTweaks.asi, CompleteTweaks.ini, README.md, LICENSE
```

On other systems any i686 MinGW-w64 toolchain works (`i686-w64-mingw32-gcc`, `-as`, `-objcopy`).

What the build does:
1. Assembles the three hook bodies in `asm/` (`studgrab/grab.s` = floor hit, `studgrab/touch.s` = mid-air,
   `stutterfix/hyst.s` = preload hysteresis) into raw machine code (`build/*.bin`).
2. `tools/gen_cave_code.py` embeds that machine code in `src/cave_code.h`.
3. Compiles `src/completetweaks.c` into a 32-bit DLL named `CompleteTweaks.asi`.

## How it works (short version)

- `.asi` files are ordinary Windows DLLs with a different extension. The ASI loader (`dinput8.dll`) is
  loaded by the game as if it were DirectInput, and it loads every `.asi` in the folder.
- The Steam executable is protected by SteamStub, which decrypts the code after start-up. complete-tweaks waits
  until the expected original bytes appear at each fix's patch sites, and patches nothing for a fix whose bytes
  never match. The two fixes are installed independently: if one is not found, the other is still installed, and
  the log says which.
- Both fixes keep their code in unused space at the end of the executable's code section, in disjoint ranges
  (`0x750700`-`0x750800` for the stutter hook, `0x750840`-`0x751000` for the stud hooks).
- Stud pickup: `0x46B910`, called on every bounce, jumps to a floor-hit check (player in reach, then collect), and
  `0x42CF20`, called every frame while a stud flies, to a mid-air check (only when `StudGrabMode > 1`). Collection
  calls the game's own functions (`0x46C610`, `0x46B1D0`, `0x64AC90`), in the same order the game uses.
- Preload hysteresis: `0x56084A` (inside `FUN_005606d0`, the per-frame "which section to preload" check) jumps to
  a small routine (`0x750700`) that scales the distance of the exit whose section is already preloaded, then returns
  to the game's own comparison.
- Preload yield: at `0x4FF0E1` (inside `FUN_004ff0c0`, "sleep while the loader runs"), the instruction that loads
  the sleep time is replaced by 0.
- Shader cache: the game's import of `D3DXCompileShader` (import table slot `0x751320`) is pointed at a wrapper in
  the `.asi`. On a cache miss the wrapper releases the render lock (critical section `0x91EF70 + id*0x18`, id at
  `0x297AE20`) if the calling thread holds it, compiles, takes the lock back, and stores the bytecode. On a hit it
  returns the stored bytecode (`D3DXCreateBuffer` + `D3DXGetShaderConstantTable`).

The full story is in [docs/RESEARCH.md](docs/RESEARCH.md): addresses, structures, the comparison with LEGO Star
Wars II, how the stutter was measured, the dead ends, and how each finding was made.

## Repository layout

```
src/completetweaks.c     the mod: waits for SteamStub, reads the INI, writes both sets of patches
asm/studgrab/            stud hook bodies: grab.s, touch.s, players.inc, collect.inc (Intel syntax, GNU as)
asm/stutterfix/hyst.s    preload hysteresis hook
tools/gen_cave_code.py   embeds the assembled hooks into src/cave_code.h
tools/studgrab/          research scripts and Ghidra script used for the stud pickup
tools/stutterfix/        research scripts and Ghidra script used for the stutter fixes
docs/RESEARCH.md         reverse-engineering notes and findings (part 1 stud pickup, part 2 stutter)
CompleteTweaks.ini       default configuration
```

## Bugs and contributing

If you find a bug, something that does not work well or a new problem in the game, for example at high frame rates, open
an [issue](https://github.com/MathiusSolis/complete-tweaks/issues) in this repository. It helps a lot to say:
- in which level it happens, and when;
- your frame rate, and whether you play on Windows or Linux;
- whether it also happens without the mod;
- the mod's log file (`CompleteTweaks.log`).

If you want to fix it yourself, pull requests are welcome. The idea is to gather the improvements here, so that they
are useful to everyone.

## Related mods

- [SagaTweaks](https://github.com/rootBrz/SagaTweaks) by rootBrz: works alongside complete-tweaks.
- [trilogy-tweaks](https://github.com/MathiusSolis/trilogy-tweaks): widescreen fix for LEGO Star Wars II.
- [lsw-tweaks](https://github.com/MathiusSolis/lsw-tweaks): add-on for the widescreen patch of LEGO Star Wars (2005).
- [pirates-tweaks](https://github.com/MathiusSolis/pirates-tweaks): LEGO Pirates of the Caribbean.
- [indy-tweaks](https://github.com/MathiusSolis/indy-tweaks): LEGO Indiana Jones: The Original Adventures.
- [indy-adventures-tweaks](https://github.com/MathiusSolis/indy-adventures-tweaks): LEGO Indiana Jones 2: The Adventure Continues.
- [lego-batman2-tweaks](https://github.com/MathiusSolis/lego-batman2-tweaks): LEGO Batman 2: DC Super Heroes.
- The LEGO Movie Videogame: [lego-movie-tweaks](https://github.com/MathiusSolis/lego-movie-tweaks).
- LEGO Jurassic World: [lego-jurassic-world-tweaks](https://github.com/MathiusSolis/lego-jurassic-world-tweaks).
- LEGO Marvel's Avengers: [lego-marvel-avengers-tweaks](https://github.com/MathiusSolis/lego-marvel-avengers-tweaks).
- LEGO Marvel Super Heroes: [lego-marvel-super-heroes-tweaks](https://github.com/MathiusSolis/lego-marvel-super-heroes-tweaks).
- LEGO Harry Potter: Years 5-7: [lego-harry-potter-years-5-7-tweaks](https://github.com/MathiusSolis/lego-harry-potter-years-5-7-tweaks).
- LEGO Harry Potter Collection: [lego-harry-potter-collection-tweaks](https://github.com/MathiusSolis/lego-harry-potter-collection-tweaks).

## Credits

- [SagaTweaks](https://github.com/rootBrz/SagaTweaks) by rootBrz: its documentation (`docs/REVERSING.md`,
  `docs/CLASSES.md`) explained how to dump the SteamStub-decrypted code and gave the first known addresses, and its
  source gave the file-system function addresses used while tracing. complete-tweaks does not include SagaTweaks
  code and does not touch any address SagaTweaks patches.
- [Ultimate ASI Loader](https://github.com/ThirteenAG/Ultimate-ASI-Loader) by ThirteenAG.
- Tools: Ghidra, capstone, GNU binutils/MinGW-w64, gdb, Linux `perf`.

## License

GPL-3.0-only, see [LICENSE](LICENSE). LEGO, Star Wars and the game belong to their respective owners. This
repository contains no game files.
