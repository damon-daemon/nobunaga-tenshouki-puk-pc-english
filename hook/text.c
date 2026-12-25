/* Text engine patches: proportional Latin font (VWF) and a bigger MESSAGE buffer.

   Same engine as Sangokushi V for Windows. All text goes through Draw::putc 0x4ae414 (thiscall, one byte; puts
   0x4ae54e and printf 0x4ae5b0 call it): two bytes = a 16x16 glyph, x (0x4e67d8) += 16; one byte = an 8x16 glyph,
   x += 8 at 0x4ae512. The draw method 0x4ae370 gets the 8x16 glyph from 0x44a4f9(ch, buf): 16 rows, bit 7 = left,
   made with TextOutA. Here that call goes to half_glyph() (our font for ' '..'~' and the macron vowels) and the
   advance becomes ADV[ch]. build/font.h: tools/fontgen.py.

   MESSAGE buffer 0x4dbb58 (0x8000 bytes, allocated at 0x4988ca): block 0 at +0, the current block at +0x1ea9
   (0x46bf7d lookup, 0x46bfc3 BFILE / 0x46c009 MESSAGE load). English needs more: MSG_BUF / MSG_SPLIT.

   Every patch checks the FNV-1a hash of the bytes it replaces (no Koei bytes stored here). */
typedef unsigned char u8;
typedef unsigned int u32;
typedef int BOOL;
#define WINAPI __stdcall
__declspec(dllimport) BOOL WINAPI VirtualProtect(void *, u32, u32, u32 *);
#include "font.h"           /* FONT[256][16], HAVE[256], ADV[256] */
#define MSG_BUF   0x20000u  /* clean 0x8000 */
#define MSG_UNPACK 0x10000u /* clean 0x5000: scratch buffer 0x4dc838, every block is unpacked into it */
#define MSG_SPLIT 0x4000u   /* clean 0x1ea9 (tools/msgfile.py SPLIT) */

int text_ok, text_bad;
void hook_note(const char *s, u32 a, u32 b);
void puts_stub(void);       /* names.c */
int __cdecl measure(int *lines, const u8 *s);  /* wrap.c */
int __cdecl measure_news(const u8 *s, int *lines, const u8 *title);
int __cdecl text_units(const u8 *s);
void button_stub(void);
void u_ebx(void); void u_esi(void); void u_ebp(void); void p_ebx(void); void p_ebp(void);
u8 *__cdecl side_copy62(u8 *dst, const u8 *src);
int __cdecl vert_len(const u8 *s);
u8 *__cdecl title_copy(const u8 *src, u8 *dst, u32 n);
u8 *__cdecl side_copy34(u8 *dst, const u8 *src);
int __cdecl vprintf_names(void (__cdecl *cb)(int), const char *fmt, void *va);

static u32 fnv(const u8 *p, u32 n)
{
    u32 h = 0x811c9dc5u;
    while (n--) h = (h ^ *p++) * 16777619u;
    return h;
}
static void put32(u8 *p, u32 v) { p[0] = (u8)v; p[1] = (u8)(v >> 8); p[2] = (u8)(v >> 16); p[3] = (u8)(v >> 24); }

static void patch(u32 va, u32 len, u32 check, const u8 *new)
{
    u8 *at = (u8 *)va;
    u32 old;
    if (fnv(at, len) != check) { text_bad++; hook_note("text patch bad at / hash", va, fnv(at, len)); return; }
    VirtualProtect(at, len, 0x40, &old);
    for (u32 k = 0; k < len; k++) at[k] = new[k];
    VirtualProtect(at, len, old, &old);
    text_ok++;
}
/* E8/E9 rel32 to target, rest of len filled with nop. */
static void branch(u32 va, u32 len, u32 check, u8 op, const void *target)
{
    u8 b[16];
    b[0] = op;
    put32(b + 1, (u32)target - (va + 5));
    for (u32 k = 5; k < len; k++) b[k] = 0x90;
    patch(va, len, check, b);
}
/* the imm32 at va + off (instruction of len bytes) */
static void imm(u32 va, u32 len, u32 off, u32 check, u32 v)
{
    u8 b[16];
    for (u32 k = 0; k < len; k++) b[k] = ((u8 *)va)[k];
    put32(b + off, v);
    patch(va, len, check, b);
}

typedef void (__cdecl *glyph_fn)(int, u8 *);
static void __cdecl half_glyph(int ch, u8 *buf)
{
    if (HAVE[ch & 255]) {
        for (int y = 0; y < 16; y++) buf[y] = FONT[ch & 255][y];
        return;
    }
    ((glyph_fn)0x44a4f9)(ch, buf);
}

/* replaces `add dword [0x4e67d8], 8` in putc (ebp frame, [ebp+8] = the byte); goes on at 0x4ae519 */
void adv_stub(void);
__asm__(
    ".globl _adv_stub\n"
    "_adv_stub:\n"
    "    movzbl 8(%ebp), %eax\n"
    "    movzbl _ADV(%eax), %eax\n"
    "    addl %eax, 0x4e67d8\n"
    "    pushl $0x4ae519\n"
    "    ret\n");

void text_init(void)
{
    branch(0x4ae3c4, 5, 0x20540950, 0xe8, half_glyph);
    branch(0x4ae512, 7, 0xe1b61c12, 0xe9, adv_stub);
    branch(0x4ae54e, 5, 0xb10d34e7, 0xe9, puts_stub);
    branch(0x4ae5d1, 5, 0xea45843c, 0xe8, vprintf_names);
    branch(0x4ad2b2, 5, 0x5532a95e, 0xe9, measure);
    branch(0x40d137, 5, 0xbecaf22b, 0xe9, measure_news);
    branch(0x485ce7, 5, 0xf829627e, 0xe9, button_stub);
    /* strlen calls whose result * 8 (or * 4) is a width: titles, centred names, menu widths */
    static const struct { u32 va, h; const void *fn; } UNITS[] = {
        { 0x40d012, 0xfd227521, text_units },
        { 0x41abb9, 0x24ecf850, p_ebp },
        { 0x427d2b, 0xa67894ad, u_ebx },
        { 0x456210, 0x20e0db2a, u_esi },
        { 0x47bb60, 0x4aa4a72b, p_ebx },
        { 0x47d0b1, 0xd07cf7af, p_ebx },
        { 0x485a8d, 0xcbc13c70, text_units },
        { 0x49e892, 0x8fe57d63, u_ebp },
        { 0x49e8f7, 0x130ccf1d, u_ebp },
        { 0x4a3cb1, 0x0115e118, text_units },
        { 0x4a4018, 0x985836e1, text_units },
    };
    for (u32 i = 0; i < sizeof UNITS / sizeof *UNITS; i++) branch(UNITS[i].va, 5, UNITS[i].h, 0xe8, UNITS[i].fn);
    patch(0x4a89ee, 7, 0xde73c239, (const u8 *)"\x90\x90\x90\x90\x90\x90\x90");   /* list cells cut at their byte width: wrap.c CELL */
    branch(0x478a30, 5, 0x1011a580, 0xe8, title_copy);
    patch(0x478a35, 4, 0xb56fd695, (const u8 *)"\x90\x90\x90\x90");      /* its [ebp-7] = 0 */
    /* message formatter 0x46c26d: words put into a message (code 02) go through a 20-byte buffer on the stack, longer
       English ran over the return address ("No one is worth recruiting"): 124 bytes */
    patch(0x46c27f, 3, 0x93e8312a, (const u8 *)"\x83\xec\x7c");
    patch(0x46c2be, 3, 0x7578a511, (const u8 *)"\x8d\x45\x84");
    patch(0x46c2c1, 4, 0x578b1918, (const u8 *)"\xc6\x45\x84\x00");
    patch(0x46c2ce, 4, 0x8254c13a, (const u8 *)"\x80\x7d\x84\x00");
    patch(0x46c2d4, 3, 0x7578a511, (const u8 *)"\x8d\x45\x84");
    /* the same in the face editor (0x4062e1: "Mediocre" + "Elderly" in 12 bytes) and input fields (0x4859e0: 16 bytes) */
    patch(0x4062e4, 3, 0x9be83dc2, (const u8 *)"\x83\xec\x1c");
    patch(0x406305, 3, 0x8d66d621, (const u8 *)"\x8d\x4d\xe4");
    patch(0x406311, 3, 0x7d51a239, (const u8 *)"\x8d\x55\xe4");
    patch(0x406324, 3, 0x8d66d621, (const u8 *)"\x8d\x4d\xe4");
    patch(0x4859e7, 3, 0x8fe82ade, (const u8 *)"\x83\xec\x60");
    patch(0x485a43, 3, 0x9166dc6d, (const u8 *)"\x8d\x4d\xa0");
    patch(0x485a59, 3, 0x9166dc6d, (const u8 *)"\x8d\x4d\xa0");
    patch(0x485a88, 3, 0x9166dc6d, (const u8 *)"\x8d\x4d\xa0");
    patch(0x485ab5, 3, 0x9166dc6d, (const u8 *)"\x8d\x4d\xa0");
    /* vertical labels: one letter per line, 11 px apart (wrap.c vert_len) */
    branch(0x485e68, 7, 0xbede4460, 0xe8, vert_len);
    patch(0x485eb3, 3, 0xa31f3f18, (const u8 *)"\x88\x45\xfd");                 /* the copy ends after 1 byte */
    patch(0x485eb7, 6, 0x69e6a7e4, (const u8 *)"\x83\xc7\x07\x83\xc6\x00");
    patch(0x485efb, 2, 0xcf4015ed, (const u8 *)"\x6a\x01");
    patch(0x485f33, 8, 0x60fa704d, (const u8 *)"\x83\x45\xf0\x0b\x83\x45\xf4\x01");
    /* strcpy calls that put a message into a window object's fixed field (wrap.c) */
    static const struct { u32 va, h, cap; } COPIES[] = {
        { 0x4a1a42, 0x0a3eec9c, 62 },
        { 0x4a1e8d, 0xe36a44fd, 62 },
        { 0x42e6bc, 0x2d370b21, 62 },
        { 0x4a216a, 0xf56622c9, 62 },
        { 0x4a1a5e, 0xb647aff0, 34 },
        { 0x4a1cf0, 0x477ec063, 34 },
        { 0x4169f7, 0x39edfc56, 34 },
        { 0x418636, 0xf3623edd, 34 },
        { 0x42f4a8, 0x325bdb57, 34 },
        { 0x445822, 0x025a4108, 34 },
        { 0x417e4c, 0xa6ca5607, 34 },
        { 0x4555b8, 0x5a65ffce, 34 },
        { 0x457a83, 0x8b20a3a6, 34 },
        { 0x47548f, 0x305d09c6, 34 },
        { 0x495611, 0xdc6ae7a0, 34 },
        { 0x478958, 0xd15c1314, 34 },
        { 0x477e90, 0x76724e71, 34 },
    };
    for (u32 i = 0; i < sizeof COPIES / sizeof *COPIES; i++)
        branch(COPIES[i].va, 5, COPIES[i].h, 0xe8, COPIES[i].cap == 62 ? side_copy62 : side_copy34);
    imm(0x4987dc, 5, 1, 0xca4a0e57, MSG_UNPACK);
    imm(0x4988ca, 5, 1, 0xff087047, MSG_BUF);
    imm(0x46bf7d, 5, 1, 0x4f0bc542, MSG_SPLIT);
    imm(0x46bfc3, 6, 2, 0x12a47e79, MSG_SPLIT);
    imm(0x46c009, 6, 2, 0x12a47e79, MSG_SPLIT);
}
