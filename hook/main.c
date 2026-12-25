/* Our N6PWAV.DLL for Nobunaga no Yabou Tenshouki with Power-Up Kit (Windows 95): runtime patches of TENSHOU.EXE.

   The game keeps its sound effects in N6PWAV.DLL (one export: LoadWaveResource). Ours takes that name, the player's
   original is renamed to N6PWAVJ.DLL and serves the calls. No file of the game is changed, and since only this game
   has a N6PWAV.DLL, Wine loads ours without an override. The loader runs our DllMain before the EXE's first
   instruction: patches (exepatch.c, text.c) and the data file redirect (datafiles.c) go in there. */
typedef unsigned char u8;
typedef unsigned int u32;
typedef int BOOL;
typedef void *HANDLE;
#define WINAPI __stdcall
__declspec(dllimport) BOOL WINAPI VirtualProtect(void *, u32, u32, u32 *);
__declspec(dllimport) HANDLE WINAPI LoadLibraryA(const char *);
__declspec(dllimport) void *WINAPI GetProcAddress(HANDLE, const char *);
__declspec(dllimport) u32 WINAPI GetModuleFileNameA(HANDLE, char *, u32);

void log_init(HANDLE self);                  /* log.c: TEXTLOG.TXT, only if it exists */
void hook_note(const char *s, u32 a, u32 b);
void exe_patches(u8 *base);                  /* exepatch.c */
extern int patch_ok, patch_bad;
void text_init(void);                        /* text.c */
extern int text_ok, text_bad;
void data_init(HANDLE self, void *real_CreateFileA);   /* datafiles.c */
void *__stdcall h_CreateFileA(const char *, u32, u32, void *, u32, u32, HANDLE);
void help_init(void *real_WinHelpA);
BOOL WINAPI h_WinHelpA(HANDLE, const char *, u32, u32);

#define GAME_STAMP 1037696618u               /* TENSHOU.EXE PE timestamp (2002 rerelease) */
static HANDLE self;

typedef void *(__cdecl *lwr_fn)(int id, u32 *size);
__declspec(dllexport) void *__cdecl LoadWaveResource(int id, u32 *size)
{
    static lwr_fn real;
    if (!real) {
        char p[300];
        int n = (int)GetModuleFileNameA(self, p, 260), d = 0;
        const char *f = "N6PWAVJ.DLL";
        HANDLE h;
        for (int i = 0; i < n; i++) if (p[i] == '\\' || p[i] == '/') d = i + 1;
        while (*f) p[d++] = *f++;
        p[d] = 0;
        if ((h = LoadLibraryA(p))) real = (lwr_fn)GetProcAddress(h, "LoadWaveResource");
        if (!real) { hook_note("N6PWAVJ.DLL missing", 0, 0); return 0; }
    }
    return real(id, size);
}

static int streqi(const char *a, const char *b)
{
    for (;; a++, b++) {
        if ((*a | 0x20) != (*b | 0x20)) return 0;
        if (!*a) return 1;
    }
}

static void **import_slot(u8 *base, const char *dll, const char *fn)
{
    u32 pe = *(u32 *)(base + 0x3c), irva = *(u32 *)(base + pe + 0x80);
    for (u32 *d = (u32 *)(base + irva); d[3]; d += 5) {
        if (!streqi((const char *)(base + d[3]), dll) || !d[0]) continue;
        u32 *names = (u32 *)(base + d[0]);
        for (int i = 0; names[i]; i++)
            if (!(names[i] & 0x80000000) && streqi((const char *)(base + names[i] + 2), fn))
                return (void **)(base + d[4]) + i;
    }
    return 0;
}

BOOL WINAPI DllMain(HANDLE inst, u32 reason, void *res)
{
    (void)res;
    if (reason == 1) {
        u8 *peb, *exe;
        void **cfa;
        u32 old;
        __asm__("movl %%fs:0x30, %0" : "=r"(peb));
        exe = *(u8 **)(peb + 8);
        self = inst;
        log_init(inst);
        if (exe != (u8 *)0x400000 || *(u32 *)(exe + *(u32 *)(exe + 0x3c) + 8) != GAME_STAMP) {
            hook_note("not the known TENSHOU.EXE", (u32)exe, 0);
            return 1;
        }
        exe_patches(exe);
        hook_note("exe patches ok/bad", patch_ok, patch_bad);
        text_init();
        hook_note("text patches ok/bad", text_ok, text_bad);
        if ((cfa = import_slot(exe, "KERNEL32.dll", "CreateFileA"))) {
            data_init(inst, *cfa);
            VirtualProtect(cfa, 4, 0x04, &old);
            *cfa = (void *)h_CreateFileA;
            VirtualProtect(cfa, 4, old, &old);
        }
        if ((cfa = import_slot(exe, "USER32.dll", "WinHelpA"))) {
            help_init(*cfa);
            VirtualProtect(cfa, 4, 0x04, &old);
            *cfa = (void *)h_WinHelpA;
            VirtualProtect(cfa, 4, old, &old);
        }
    }
    return 1;
}
