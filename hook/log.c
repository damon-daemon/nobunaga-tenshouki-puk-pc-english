/* Log for tests: TEXTLOG.TXT next to our DLL, written only if it exists (tools/install.py --log on). */
typedef unsigned int u32;
typedef int BOOL;
typedef void *HANDLE;
#define WINAPI __stdcall
__declspec(dllimport) HANDLE WINAPI CreateFileA(const char *, u32, u32, void *, u32, u32, HANDLE);
__declspec(dllimport) BOOL WINAPI WriteFile(HANDLE, const void *, u32, u32 *, void *);
__declspec(dllimport) u32 WINAPI SetFilePointer(HANDLE, int, int *, u32);
__declspec(dllimport) u32 WINAPI GetModuleFileNameA(HANDLE, char *, u32);
__declspec(dllimport) u32 WINAPI GetFileAttributesA(const char *);

int log_on;
static HANDLE lf = (HANDLE)-1;
static char buf[512];
static int lp;

void log_init(HANDLE self)
{
    char p[300];
    int n = (int)GetModuleFileNameA(self, p, 260), d = 0;
    const char *f = "TEXTLOG.TXT";
    for (int i = 0; i < n; i++) if (p[i] == '\\' || p[i] == '/') d = i + 1;
    while (*f) p[d++] = *f++;
    p[d] = 0;
    if (GetFileAttributesA(p) == 0xffffffffu) return;
    lf = CreateFileA(p, 0x40000000u, 3, 0, 3 /* OPEN_EXISTING */, 0x80, 0);
    if (lf != (HANDLE)-1) { SetFilePointer(lf, 0, 0, 2); log_on = 1; }
}

static void put(const char *s) { while (*s && lp < (int)sizeof buf - 2) buf[lp++] = *s++; }
static void hex(u32 v)
{
    for (int i = 28; i >= 0; i -= 4) buf[lp++] = "0123456789abcdef"[(v >> i) & 15];
}

void hook_note(const char *s, u32 a, u32 b)
{
    u32 w;
    if (lf == (HANDLE)-1) return;
    lp = 0;
    put(s); put(" "); hex(a); put(" "); hex(b);
    buf[lp++] = '\r'; buf[lp++] = '\n';
    WriteFile(lf, buf, lp, &w, 0);
}

/* a string line (file names etc.) */
void hook_str(const char *pre, const char *s)
{
    u32 w;
    if (lf == (HANDLE)-1) return;
    lp = 0;
    put(pre); put(" "); put(s);
    buf[lp++] = '\r'; buf[lp++] = '\n';
    WriteFile(lf, buf, lp, &w, 0);
}
