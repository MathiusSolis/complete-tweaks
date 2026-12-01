/*
 * CompleteTweaks for LEGO Star Wars: The Complete Saga (Steam exe).
 *
 * One .asi that contains two fixes, merged unchanged from the former StudGrab and StutterFix mods:
 *
 * StudGrab (stud pickup, options in CompleteTweaks.ini, section [StudGrab]):
 *   Studs keep their original bounce. A stud is collected when it hits the floor (and, optionally, in mid-air)
 *   while a player who is able to collect stands within range. Collection uses the game's own sequence.
 *   0x46b910  stud bounce callback    -> floor-hit check  (code at 0x750840)
 *   0x42cf20  stud per-frame callback -> mid-air check    (code at 0x750b00)
 *
 * StutterFix (no options: the fixes are on or off):
 *   Fix 1, preload hysteresis: hook at 0x56084A (code at 0x750700, factor at 0x7507C0). FUN_005606d0 runs every
 *     frame and preloads the section behind the closest level exit; when two exits are about equally far the
 *     preload flips A, C, A, C... The exit whose section is already (being) preloaded counts as HYST_FACTOR x
 *     its distance.
 *   Fix 2, preload yield: the argument load at 0x4FF0E1 (Sleep(ms) while the loader runs) becomes 0.
 *   Fix 3, shader compilation without the render lock (+ disk cache): the import of D3DXCompileShader
 *     (IAT 0x751320) is redirected to CachedCompileShader, which releases the engine's render lock (0x297AE20)
 *     while compiling and caches the bytecode in CompleteTweaks-cache\ next to the .asi.
 *
 * Memory layout (all inside the zero-filled slack at the end of .text, 0x7506de..0x751000, except the IAT slot):
 *   0x750700..0x750800  StutterFix: hysteresis code (0x44 bytes) + factor at 0x7507C0
 *   0x750840..0x750A00  StudGrab:   floor-hit code
 *   0x750A00..0x750A20  StudGrab:   data
 *   0x750B00..0x751000  StudGrab:   mid-air code
 *   0x751320            StutterFix: IAT slot, outside the slack
 * The ranges are disjoint (checked at compile time below) and the "must be empty" checks of each fix only cover
 * that fix's own ranges, so neither fix's bytes can make the other's check fail, whatever the install order.
 *
 * Every site is checked against its original bytes; nothing is patched if they do not match. The two fixes are
 * installed independently: if one fix's bytes are not found the other is still installed.
 */
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "cave_code.h"

/* ---- StudGrab addresses ---- */
#define SITE_GRAB   0x0046B910u
#define SITE_TOUCH  0x0042CF20u
#define CAVE_GRAB   0x00750840u
#define CAVE_TOUCH  0x00750B00u
#define DATA_BASE   0x00750A00u   /* +0 floor normal, +4 margin, +8 mode byte, +0xc floor delay, +0x10 air delay */
#define SLACK_END   0x00751000u
#define DELAY_SPAN  1.5f          /* seconds per unit of StudGrabMode */

/* ---- StutterFix addresses ---- */
#define SITE_HYST   0x0056084Au
#define CAVE_HYST   0x00750700u
#define DATA_HYST   0x007507C0u   /* float factor, referenced by asm/stutterfix/hyst.s */
#define CAVE_END    0x00750800u
#define SITE_YIELD  0x004FF0E1u
#define IAT_COMPILE 0x00751320u   /* game import slot for d3dx9_35!D3DXCompileShader */
#define LOCK_ID_PTR 0x0297AE20u   /* id of the engine's render lock */
#define LOCK_TABLE  0x0091EF70u   /* CRITICAL_SECTION table, 0x18 bytes each, ids 1..12 (FUN_004ffaa0) */
#define HYST_FACTOR 0.5f          /* switch preload only when another exit is 2x closer (tested in-game) */

/* The two fixes must not overlap. StutterFix: [CAVE_HYST, CAVE_END), StudGrab: [CAVE_GRAB, SLACK_END). */
_Static_assert(CAVE_END <= CAVE_GRAB, "StutterFix cave overlaps StudGrab cave");
_Static_assert(CAVE_HYST + sizeof k_hyst_code <= DATA_HYST, "hysteresis code overlaps its data");
_Static_assert(DATA_HYST + 4 <= CAVE_END, "hysteresis data outside its cave");
_Static_assert(CAVE_GRAB + sizeof k_grab_code <= DATA_BASE, "floor-hit code overlaps StudGrab data");
_Static_assert(DATA_BASE + 0x14 <= CAVE_TOUCH, "StudGrab data overlaps mid-air code");
_Static_assert(CAVE_TOUCH + sizeof k_touch_code <= SLACK_END, "mid-air code exceeds the slack");
_Static_assert(IAT_COMPILE >= SLACK_END, "IAT slot inside the code slack");

static const unsigned char k_orig_grab[9]  = {0x51, 0xd9, 0xee, 0xd8, 0x1d, 0x64, 0x93, 0x87, 0x00};
static const unsigned char k_orig_touch[5] = {0x57, 0x8b, 0x7c, 0x24, 0x08};
/* fld dword [esp+0x20]; add esp,0xc */
static const unsigned char k_orig_hyst[7]  = {0xd9, 0x44, 0x24, 0x20, 0x83, 0xc4, 0x0c};
/* mov eax,[esp+4]; push eax; call [Sleep] */
static const unsigned char k_orig_yield[11] = {0x8b, 0x44, 0x24, 0x04, 0x50, 0xff, 0x15, 0xac, 0x10, 0x75, 0x00};

static int Write(uintptr_t addr, const void *bytes, size_t len);
static FILE *g_log;
static char g_ini[MAX_PATH + 8];
static char g_cache_dir[MAX_PATH + 16];
static CRITICAL_SECTION g_log_cs;

static void Log(const char *msg)
{
    if (g_log) {
        EnterCriticalSection(&g_log_cs);
        fprintf(g_log, "%s\n", msg);
        fflush(g_log);
        LeaveCriticalSection(&g_log_cs);
    }
}

/* ---- Fix 3: shader cache ------------------------------------------------------------------------------------ */

typedef struct { const char *Name, *Definition; } Macro;                       /* D3DXMACRO */
typedef HRESULT (WINAPI *CompileShaderFn)(const char *src, UINT len, const Macro *defines, void *include,
                                          const char *function, const char *profile, DWORD flags,
                                          void **shader, void **errors, void **constants);
typedef HRESULT (WINAPI *CreateBufferFn)(DWORD size, void **buffer);
typedef HRESULT (WINAPI *GetConstantTableFn)(const DWORD *function, void **table);
typedef void *(WINAPI *BufPtrFn)(void *buf);                                    /* ID3DXBuffer vtable [3] */
typedef DWORD (WINAPI *BufSizeFn)(void *buf);                                   /* ID3DXBuffer vtable [4] */

static CompileShaderFn g_real_compile;
static CreateBufferFn g_create_buffer;
static GetConstantTableFn g_get_constants;
static volatile LONG g_hits, g_misses, g_unlocked;

/* If this thread holds the engine's render lock, release it completely and return how many times it was held.
 * D3DXCompileShader only turns HLSL into bytecode and never touches the device, so the main thread can keep
 * rendering while a background thread compiles. */
static LONG ReleaseRenderLock(CRITICAL_SECTION **out)
{
    int id = *(volatile int *)LOCK_ID_PTR;
    CRITICAL_SECTION *cs;
    LONG n;

    *out = NULL;
    if (id < 1 || id > 12)
        return 0;
    cs = (CRITICAL_SECTION *)(LOCK_TABLE + (uintptr_t)id * 0x18);
    if ((DWORD)(ULONG_PTR)cs->OwningThread != GetCurrentThreadId())
        return 0;
    n = cs->RecursionCount;
    for (LONG i = 0; i < n; i++)
        LeaveCriticalSection(cs);
    *out = cs;
    return n;
}

static void RetakeRenderLock(CRITICAL_SECTION *cs, LONG n)
{
    for (LONG i = 0; i < n; i++)
        EnterCriticalSection(cs);
}

#define CACHE_MAGIC 0x31435346u   /* "FSC1" */

static unsigned long long Fnv(unsigned long long h, const void *data, size_t len)
{
    const unsigned char *p = (const unsigned char *)data;

    for (size_t i = 0; i < len; i++)
        h = (h ^ p[i]) * 0x100000001b3ULL;
    return h;
}

static unsigned long long CacheKey(const char *src, UINT len, const Macro *defines, const char *function,
                                   const char *profile, DWORD flags)
{
    unsigned long long h = 0xcbf29ce484222325ULL;

    h = Fnv(h, &len, sizeof len);
    h = Fnv(h, src, len);
    for (; defines && defines->Name; defines++) {
        h = Fnv(h, defines->Name, strlen(defines->Name) + 1);
        if (defines->Definition)
            h = Fnv(h, defines->Definition, strlen(defines->Definition) + 1);
    }
    h = Fnv(h, function ? function : "", function ? strlen(function) + 1 : 1);
    h = Fnv(h, profile ? profile : "", profile ? strlen(profile) + 1 : 1);
    h = Fnv(h, &flags, sizeof flags);
    return h;
}

static void CachePath(char *out, size_t n, unsigned long long key)
{
    snprintf(out, n, "%s\\%016llx.bin", g_cache_dir, key);
}

/* Header: magic, source length, bytecode size; then the bytecode. */
static int CacheLoad(unsigned long long key, UINT srclen, void **shader, void **constants)
{
    char path[MAX_PATH + 48];
    DWORD hdr[3], got;
    HANDLE f;
    void *buf = NULL;
    int ok = 0;

    CachePath(path, sizeof path, key);
    f = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, 0, NULL);
    if (f == INVALID_HANDLE_VALUE)
        return 0;
    if (ReadFile(f, hdr, sizeof hdr, &got, NULL) && got == sizeof hdr && hdr[0] == CACHE_MAGIC &&
        hdr[1] == srclen && hdr[2] > 0 && hdr[2] < (16u << 20) &&
        SUCCEEDED(g_create_buffer(hdr[2], &buf))) {
        void *code = ((BufPtrFn)(*(void ***)buf)[3])(buf);
        if (ReadFile(f, code, hdr[2], &got, NULL) && got == hdr[2] &&
            (!constants || SUCCEEDED(g_get_constants((const DWORD *)code, constants)))) {
            *shader = buf;
            ok = 1;
        } else {
            ((void (WINAPI *)(void *))(*(void ***)buf)[2])(buf);                 /* Release */
        }
    }
    CloseHandle(f);
    return ok;
}

static void CacheStore(unsigned long long key, UINT srclen, void *shader)
{
    char path[MAX_PATH + 48], tmp[MAX_PATH + 64];
    void *code = ((BufPtrFn)(*(void ***)shader)[3])(shader);
    DWORD hdr[3] = {CACHE_MAGIC, srclen, ((BufSizeFn)(*(void ***)shader)[4])(shader)}, put;
    HANDLE f;
    int ok;

    CachePath(path, sizeof path, key);
    snprintf(tmp, sizeof tmp, "%s.%lu", path, GetCurrentThreadId());
    f = CreateFileA(tmp, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, 0, NULL);
    if (f == INVALID_HANDLE_VALUE)
        return;
    ok = WriteFile(f, hdr, sizeof hdr, &put, NULL) && put == sizeof hdr &&
         WriteFile(f, code, hdr[2], &put, NULL) && put == hdr[2];
    CloseHandle(f);
    if (!ok || !MoveFileExA(tmp, path, MOVEFILE_REPLACE_EXISTING))
        DeleteFileA(tmp);
}

static HRESULT WINAPI CachedCompileShader(const char *src, UINT len, const Macro *defines, void *include,
                                          const char *function, const char *profile, DWORD flags,
                                          void **shader, void **errors, void **constants)
{
    char line[160];
    unsigned long long key;
    LARGE_INTEGER t0, t1, fq;
    HRESULT hr;

    if (include || !src || !shader)                         /* includes are not part of the key: no caching */
        return g_real_compile(src, len, defines, include, function, profile, flags, shader, errors, constants);

    key = CacheKey(src, len, defines, function, profile, flags);
    if (CacheLoad(key, len, shader, constants)) {
        if (errors)
            *errors = NULL;
        InterlockedIncrement(&g_hits);
        return S_OK;
    }
    CRITICAL_SECTION *lock;
    LONG held = ReleaseRenderLock(&lock);
    QueryPerformanceCounter(&t0);
    hr = g_real_compile(src, len, defines, include, function, profile, flags, shader, errors, constants);
    QueryPerformanceCounter(&t1);
    RetakeRenderLock(lock, held);
    if (held)
        InterlockedIncrement(&g_unlocked);
    QueryPerformanceFrequency(&fq);
    if (SUCCEEDED(hr) && *shader)
        CacheStore(key, len, *shader);
    snprintf(line, sizeof line, "shader %016llx %s %s compiled in %.1f ms, render lock %s (cache: %ld hits, %ld new)",
             key, function ? function : "?", profile ? profile : "?",
             (double)(t1.QuadPart - t0.QuadPart) * 1000.0 / (double)fq.QuadPart,
             held ? "released" : "not held", g_hits, InterlockedIncrement(&g_misses));
    Log(line);
    return hr;
}

static const char *InstallShaderCache(void)
{
    HMODULE d3dx = GetModuleHandleA("d3dx9_35.dll");
    void *real;

    if (!d3dx)
        return "NOT installed: d3dx9_35.dll not loaded";
    real = (void *)GetProcAddress(d3dx, "D3DXCompileShader");
    g_create_buffer = (CreateBufferFn)(void *)GetProcAddress(d3dx, "D3DXCreateBuffer");
    g_get_constants = (GetConstantTableFn)(void *)GetProcAddress(d3dx, "D3DXGetShaderConstantTable");
    if (!real || !g_create_buffer || !g_get_constants)
        return "NOT installed: D3DX exports missing";
    if (*(void **)IAT_COMPILE != real)
        return "NOT installed: import slot does not hold D3DXCompileShader";
    CreateDirectoryA(g_cache_dir, NULL);
    g_real_compile = (CompileShaderFn)real;
    {
        void *hook = (void *)CachedCompileShader;
        if (!Write(IAT_COMPILE, &hook, sizeof hook))
            return "NOT installed: VirtualProtect failed";
    }
    return "on";
}

static float IniFloat(const char *key, float def)
{
    char buf[64], defs[32];

    snprintf(defs, sizeof defs, "%g", def);
    GetPrivateProfileStringA("StudGrab", key, defs, buf, sizeof buf, g_ini);
    return (float)atof(buf);
}

static int Write(uintptr_t addr, const void *bytes, size_t len)
{
    DWORD old;

    if (!VirtualProtect((void *)addr, len, PAGE_EXECUTE_READWRITE, &old))
        return 0;
    memcpy((void *)addr, bytes, len);
    VirtualProtect((void *)addr, len, old, &old);
    FlushInstructionCache(GetCurrentProcess(), (void *)addr, len);
    return 1;
}

static int IsZero(uintptr_t addr, size_t len)
{
    const unsigned char *p = (const unsigned char *)addr;

    for (size_t i = 0; i < len; i++)
        if (p[i])
            return 0;
    return 1;
}

static int Jump(uintptr_t site, uintptr_t target, size_t len)
{
    unsigned char b[16];
    int rel = (int)(target - (site + 5));

    b[0] = 0xE9;
    memcpy(b + 1, &rel, 4);
    memset(b + 5, 0x90, len - 5);
    return Write(site, b, len);
}

/* ---- StudGrab install ---- */

static void InstallStudGrab(void)
{
    char line[256];

    if (!IsZero(CAVE_GRAB, DATA_BASE - CAVE_GRAB) || !IsZero(DATA_BASE, 0x20) ||
        !IsZero(CAVE_TOUCH, SLACK_END - CAVE_TOUCH)) {
        Log("StudGrab: code slack is not empty (another mod uses it?), not patching");
        return;
    }

    float mode  = IniFloat("StudGrabMode", 1.0f);
    float range = IniFloat("StudGrabRange", 0.4f);
    if (mode < 0.0f) mode = 0.0f;
    if (mode > 2.0f) mode = 2.0f;

    struct { float floor_normal, margin; unsigned char mode, pad[3]; float floor_delay, air_delay; } data = {0.5f, range, 0, {0}, 0.0f, 0.0f};
    if (mode <= 0.0f) {
        data.mode = 0;
    } else if (mode <= 1.0f) {
        data.mode = 1;
        data.floor_delay = (1.0f - mode) * DELAY_SPAN;
    } else {
        data.mode = 2;
        data.air_delay = (2.0f - mode) * DELAY_SPAN;
    }
    if (data.mode == 0) {
        Log("StudGrab: StudGrabMode = 0: original game behaviour, nothing patched");
        return;
    }

    if (!Write(DATA_BASE, &data, sizeof data) ||
        !Write(CAVE_GRAB, k_grab_code, sizeof k_grab_code) ||
        !Write(CAVE_TOUCH, k_touch_code, sizeof k_touch_code) ||
        !Jump(SITE_GRAB, CAVE_GRAB, sizeof k_orig_grab) ||
        !Jump(SITE_TOUCH, CAVE_TOUCH, sizeof k_orig_touch)) {
        Log("StudGrab: VirtualProtect failed, patch incomplete");
        return;
    }
    snprintf(line, sizeof line, "Installed: StudGrabMode %.2f (floor delay %.2f s, air %s %.2f s), StudGrabRange %.2f",
             mode, data.floor_delay, data.mode == 2 ? "on after" : "off", data.air_delay, range);
    Log(line);
}

/* ---- StutterFix install ---- */

static const char *InstallHysteresis(void)
{
    const float factor = HYST_FACTOR;

    if (!IsZero(CAVE_HYST, CAVE_END - CAVE_HYST))
        return "NOT installed: code slack 0x750700 is in use (another mod?)";
    if (!Write(DATA_HYST, &factor, sizeof factor) ||
        !Write(CAVE_HYST, k_hyst_code, sizeof k_hyst_code) ||
        !Jump(SITE_HYST, CAVE_HYST, sizeof k_orig_hyst))
        return "NOT installed: VirtualProtect failed";
    return "on";
}

static const char *InstallYield(void)
{
    static const unsigned char b[4] = {0x31, 0xc0, 0x90, 0x90};   /* xor eax,eax; nop; nop -> Sleep(0) */

    if (!Write(SITE_YIELD, b, sizeof b))
        return "NOT installed: VirtualProtect failed";
    return "on";
}

static void InstallStutterFix(void)
{
    char line[256];
    const char *h = InstallHysteresis();
    const char *y = InstallYield();
    const char *c = InstallShaderCache();

    snprintf(line, sizeof line, "Installed: preload hysteresis (%.2f) %s, preload yield (Sleep 0) %s, shader cache %s",
             HYST_FACTOR, h, y, c);
    Log(line);
}

static int SitesMatch(const void *a, const unsigned char *ea, size_t na, const void *b, const unsigned char *eb, size_t nb)
{
    return !IsBadReadPtr((void *)a, 16) && !memcmp(a, ea, na) && !memcmp(b, eb, nb);
}

static DWORD WINAPI Install(LPVOID unused)
{
    int stud_done = 0, stutter_done = 0, i;
    (void)unused;

    /* SteamStub decrypts .text after the DLL is loaded: wait until each fix's sites hold the expected bytes and
     * install that fix as soon as they do. A fix whose bytes never show up does not hold back the other one. */
    for (i = 0; i < 1200 && !(stud_done && stutter_done); i++) {
        if (!stud_done && SitesMatch((void *)SITE_GRAB, k_orig_grab, sizeof k_orig_grab,
                                     (void *)SITE_TOUCH, k_orig_touch, sizeof k_orig_touch)) {
            InstallStudGrab();
            stud_done = 1;
        }
        if (!stutter_done && SitesMatch((void *)SITE_HYST, k_orig_hyst, sizeof k_orig_hyst,
                                        (void *)SITE_YIELD, k_orig_yield, sizeof k_orig_yield)) {
            InstallStutterFix();
            stutter_done = 1;
        }
        if (!(stud_done && stutter_done))
            Sleep(50);
    }
    if (!stud_done)
        Log("StudGrab: expected code not found, not patching (different exe version?)");
    if (!stutter_done)
        Log("StutterFix: expected code not found, not patching (different exe version?)");
    return 0;
}

BOOL WINAPI DllMain(HINSTANCE inst, DWORD reason, LPVOID reserved)
{
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        char path[MAX_PATH];
        char *dot;

        DisableThreadLibraryCalls(inst);
        GetModuleFileNameA(inst, path, MAX_PATH);
        dot = strrchr(path, '.');
        if (dot) *dot = 0;
        snprintf(g_ini, sizeof g_ini, "%s.ini", path);
        snprintf(g_cache_dir, sizeof g_cache_dir, "%s-cache", path);
        strncat(path, ".log", MAX_PATH - strlen(path) - 1);
        InitializeCriticalSection(&g_log_cs);
        g_log = fopen(path, "w");
        Log("CompleteTweaks 1.0");
        CloseHandle(CreateThread(NULL, 0, Install, NULL, 0, NULL));
    }
    return TRUE;
}
