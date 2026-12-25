/* Word wrap, window sizes and centring in px.

   English texts carry soft breaks (0x08, tools/text.py SOFT) where the build guessed a line end; hard breaks are \n. At
   print time (names.c: puts and printf end in wrap_text) the names are known, so soft breaks are reflowed as spaces to
   the px width of the place:
     - Self-sizing windows call 0x4ad2b2(&lines, text) -> longest line in bytes, * 8 + frame: dialog 0x4a40d1 (also
       0x4a449c / 0x4a4681 to place it), popup 0x4a47ba, map popup 0x46366b. Ours (measure) wraps at MEAS_W; the puts of
       these windows (MEASURED: return addresses) wraps at the same width.
     - Speech balloon 0x484467(x, y, w, h, side, text): w - 40 px (208 -> 168), lines 24 px apart for 3 lines; more lines
       get a smaller line height.
     - News 0x4a0f69: its measuring loop 0x40d137(text, &lines, title) -> longest line; printed at 0x4a141d. Flag 4 (object
       + 0x70) = a fixed window with 280 px for text.
     - other places: a soft break is a line break (SITES gives the width of the known ones).
   Centring: the game takes strlen * 8 (0x4ad1ce) or counts in the button drawer 0x485cc3; those calls go to text_units /
   button_px. */
typedef unsigned char u8;
typedef unsigned int u32;

extern const u8 ADV[256];
extern int log_on;
void hook_note(const char *s, u32 a, u32 b);
void hook_str(const char *pre, const char *s);
int names_xlat(const u8 *s, int n, u8 *out, int cap);

#define CUR_X  (*(volatile int *)0x4e67d8)
#define CUR_Y  (*(volatile int *)0x4e67dc)
#define LINE_H (*(volatile int *)0x4d3ab4)
#define CLIP   ((volatile int *)0x4e67e8)
#define ORG    ((volatile int *)0x4e67d0)
#define MEAS_W 344
#define CAP 4096

static int lead(u8 c) { return (c >= 0x81 && c <= 0x9f) || (c >= 0xe0 && c <= 0xfc); }

/* one unit at s[i] -> its px, *len = bytes */
static int unit(const u8 *s, int i, int n, int *len)
{
    if (s[i] == 0x1b) { *len = i + 3 <= n ? 3 : n - i; return 0; }
    if (lead(s[i]) && i + 1 < n) { *len = 2; return 16; }
    *len = 1;
    return ADV[s[i]];
}
static int soft(u8 c) { return c == 8 || c == '\r'; }
static int brk(u8 c) { return c == ' ' || c == '\n' || soft(c); }

/* s (n bytes) -> out: soft breaks and spaces before a word that crosses W become \n (W 0: every soft break does).
   Returns the length; *lines, *maxw. */
static int layout(const u8 *s, int n, u8 *out, int cap, int W, int *lines, int *maxw)
{
    int k = 0, x = 0, m = 0, ln = 0, l;
    for (int i = 0; i < n && k < cap - 4;) {
        u8 c = s[i];
        if (soft(c) && i + 1 < n && s[i + 1] == '\n') { i++; continue; }
        if (c == '\n' || (soft(c) && !W)) {
            out[k++] = '\n'; ln++; x = 0; i++;
            continue;
        }
        if (soft(c) || c == ' ') {
            int w = 0;
            for (int j = i + 1; j < n && !brk(s[j]); j += l) w += unit(s, j, n, &l);
            i++;
            if (W && x > 0 && w && x + ADV[' '] + w > W) { out[k++] = '\n'; ln++; x = 0; continue; }
            out[k++] = ' ';
            x += ADV[' '];
            if (x > m) m = x;
            continue;
        }
        x += unit(s, i, n, &l);
        if (x > m) m = x;
        while (l--) out[k++] = s[i++];
    }
    if (x) ln++;
    out[k] = 0;
    *lines = ln;
    *maxw = m;
    return k;
}

static int len(const u8 *s) { int n = 0; while (s[n]) n++; return n; }

/* Fixed text fields: the window objects copy their text with strcpy (speech: 63 bytes at +0x50, note: 35 bytes at
   +0x8f, ...), longer English ran into the next fields. The field gets a cut copy, the whole text is kept here under the
   field's address; side() gives it back where the text is measured or printed. */
#define SIDE 24
static struct { u8 *dst; int cut; u8 t[1024]; } sides[SIDE];
static int side_i;

const u8 *side(const u8 *p)
{
    for (int i = 0; i < SIDE; i++) {
        int k = 0;
        if (sides[i].dst != p || !p) continue;
        while (k < sides[i].cut && p[k] == sides[i].t[k]) k++;
        if (k == sides[i].cut && !p[k]) return sides[i].t;
    }
    return p;
}

static u8 *side_copy(u8 *dst, const u8 *src, int cap)
{
    int n, i, k;
    src = side(src);
    n = len(src);
    for (i = 0; i < SIDE && sides[i].dst != dst; i++) ;
    if (n > cap) {
        if (i == SIDE) i = side_i++ % SIDE;
        for (k = 0; k < n && k < 1023; k++) sides[i].t[k] = src[k];
        sides[i].t[k] = 0;
        for (k = 0; k + 1 < cap; k += lead(src[k]) ? 2 : 1) ;     /* not inside a 2-byte character */
        sides[i].dst = dst;
        sides[i].cut = n = k;
    } else if (i < SIDE) sides[i].dst = 0;
    for (k = 0; k < n; k++) dst[k] = src[k];
    dst[n] = 0;
    return dst;
}
u8 *__cdecl side_copy62(u8 *dst, const u8 *src) { return side_copy(dst, src, 62); }
u8 *__cdecl side_copy34(u8 *dst, const u8 *src) { return side_copy(dst, src, 34); }

/* Saved games list (0x478a30: copy(scenario title, 20-byte buffer, 13)): the title without its year, 19 bytes at most */
u8 *__cdecl title_copy(const u8 *src, u8 *dst, u32 n)
{
    u32 k = 0;
    (void)n;
    for (; k < 19 && src[k] && !(src[k] == ' ' && src[k + 1] == '('); k++) dst[k] = src[k];
    dst[k] = 0;
    return dst;
}

static u8 nb[CAP], lb[CAP];

/* 0x4ad2b2 (cdecl) */
int __cdecl measure(int *lines, const u8 *s)
{
    int n, m;
    s = side(s);
    n = names_xlat(s, len(s), nb, CAP);
    if (n < 0) layout(s, len(s), lb, CAP, MEAS_W, lines, &m);
    else layout(nb, n, lb, CAP, MEAS_W, lines, &m);
    return (m + 7) / 8;
}

int __cdecl measure_news(const u8 *s, int *lines, const u8 *title) { (void)title; return measure(lines, s); }

int __cdecl text_px(const u8 *s)
{
    int w = 0, x = 0, l, n;
    s = side(s);
    n = names_xlat(s, len(s), nb, CAP);
    if (n >= 0) s = nb; else n = len(s);
    for (int i = 0; i < n; i += l) {
        x += unit(s, i, n, &l);
        if (s[i] == '\n' || soft(s[i])) x = 0;
        if (x > w) w = x;
    }
    return w;
}
int __cdecl text_units(const u8 *s) { return (text_px(s) + 7) / 8; }

/* The centring code is unsigned: a text wider than its field would land off the screen. These versions return at most
   the field, which the game holds in a register at the call: in 8-px units (u_) or px (p_). */
int __cdecl units_max(const u8 *s, int w) { int u = text_units(s); return u > w ? (w > 0 ? w : 0) : u; }
#define STUB(name, reg, shift) __asm__(".globl _" name "\n_" name ":\n    movl %" reg ", %eax\n    shrl $" shift ", %eax\n" \
    "    pushl %eax\n    pushl 8(%esp)\n    call _units_max\n    addl $8, %esp\n    ret\n")
STUB("u_ebx", "ebx", "0"); STUB("u_esi", "esi", "0"); STUB("u_ebp", "ebp", "0");
STUB("p_ebx", "ebx", "3"); STUB("p_ebp", "ebp", "3");

/* button label (0x485cc3): width of the first line; a label wider than the button is not drawn by the game, so at
   most the button's width */
int __cdecl button_px(const u8 *s, int w)
{
    int px = 0, l, n;
    s = side(s);
    n = names_xlat(s, len(s), nb, CAP);
    if (n >= 0) s = nb; else n = len(s);
    for (int i = 0; i < n && s[i] != '\n' && !soft(s[i]); i += l) px += unit(s, i, n, &l);
    return px > w ? w : px;
}
/* at 0x485ce7: esi = the text, [ebp+0x10] = button width; goes on at 0x485d10 with eax = px */
__asm__(
    ".globl _button_stub\n"
    "_button_stub:\n"
    "    pushl 0x10(%ebp)\n"
    "    pushl %esi\n"
    "    call _button_px\n"
    "    addl $8, %esp\n"
    "    pushl $0x485d10\n"
    "    ret\n");

/* vertical labels (0x485e5c, buttons 20 x 38 px in the Organize window): the game stacks 2-byte characters; ours are
   one letter per line, 3 lines (text.c patches the steps) */
int __cdecl vert_len(const u8 *s) { int n = len(s); return n > 3 ? 3 : n; }

struct site { u32 ret; int w; };
static const struct site SITES[] = {
    { 0x4a42fb, MEAS_W }, { 0x4a4913, MEAS_W }, { 0x4637a1, MEAS_W },   /* self-sizing windows */
    { 0x494ab6, 288 }, { 0x476fe4, 288 },                               /* Treasure Tales, Castle Tales: 4 lines */
    { 0x422daf, 384 }, { 0x422dd6, 384 }, { 0x422dfe, 384 },            /* scenario intro, 3 pieces of 5 lines */
};
#define BALLOON 0x4845cc
#define NEWS    0x4a1422

/* Top bar: clan (y 6) and "X Corps" (y 0x1a) in 128 px, drawn over the old text: " Corps" is dropped if too wide, the
   blanks go first (every glyph cell is 8 px wide: blanks after the text would run over the frame). */
#define TOPBAR 0x4862ec
#define TOPBAR_W 128
static int fit(const u8 *s, int n, u8 *out, int w)
{
    int x = 0, k = 0, l, a;
    while (n && s[n - 1] == ' ') n--;
    while (n && (*s == ' ')) s++, n--;
    if (text_px(s) > w - 2 && n > 6 && s[n - 6] == ' ' && s[n - 5] == 'C' && s[n - 1] == 's') n -= 6;
    while (x < w) { out[k++] = 0x7f; x += 8; }
    out[k++] = '\r';                         /* putc: back to the left margin */
    out[k++] = ' ';
    x = ADV[' '];
    for (int i = 0; i < n; i += l) {
        a = unit(s, i, n, &l);
        if (x + a > w - 1) break;
        x += a;
        for (int j = 0; j < l; j++) out[k++] = s[i + j];
    }
    out[k] = 0;
    return k;
}

/* List cells (0x4a8891 formats "%-*s", its byte cut is patched out in text.c): one line up to the clip's right edge.
   Too wide: the castle's type word goes, then the text is cut at a whole letter. */
#define CELL 0x4a8bc0
static int cell(const u8 *s, int n, u8 *out)
{
    static const char *const TYPE[] = { " Castle", " Palace", " Temple", " Hall", " Corps" };
    int room = CLIP[0] + CLIP[2] - ORG[0] - CUR_X - 1, w = room - 4, x = 0, vis = 0, end = 0, k = 0, l, nd = 0;
    for (int i = 0; i < n; i += l) {         /* end / vis: without trailing blanks */
        x += unit(s, i, n, &l);
        if (s[i] != ' ' && s[i] != 0x7f && s[i] != 1 && s[i] != 0x1b) { end = i + l; vis = x; }
    }
    if (vis > w && w > 8) {
        if (log_on) hook_note("cell too wide px / room", (u32)vis, (u32)w);
        for (int t = 0; t < 5; t++) {
            int m = len((const u8 *)TYPE[t]), j = 0;
            while (end > m && j < m && s[end - m + j] == (u8)TYPE[t][j]) j++;
            if (j == m) { end -= m; break; }
        }
    } else end = n;
    x = 0;
    /* a number that fills its "%4u" has no leading blank: right-align it with the shorter ones (8-px columns) */
    while (nd < n && s[nd] >= '0' && s[nd] <= '9') nd++;
    for (l = nd; l < n && s[l] == ' '; l++) ;
    if (nd >= 3 && l == n) {
        int pad = nd * (8 - ADV['0']);
        for (x = pad; pad & 7; pad--) out[k++] = 1;
        for (; pad > 0; pad -= 8) out[k++] = 0x7f;
        w = room;
    }
    for (int i = 0; i < n; i += l) {
        int a = unit(s, i, n, &l);
        if (s[i] != 0x1b && (i >= end || (vis > w && w > 8 && x + a > w + 1))) continue;     /* colour codes stay */
        x += a;
        for (int j = 0; j < l; j++) out[k++] = s[i + j];
    }
    for (; k < CAP - 8 && x < room; x += 8) out[k++] = 0x7f;
    out[k] = 0;
    return k;
}

static void log_text(u32 ret, const u8 *s, int n, int px)
{
    static u32 seen[512];
    static int ns;
    char t[100];
    int k = 0;
    u32 h = ret * 16777619u;
    for (int i = 0; i < n; i++) h = (h ^ s[i]) * 16777619u;
    for (int i = 0; i < ns; i++) if (seen[i] == h) return;
    if (ns < 512) seen[ns++] = h;
    hook_note("text ret / px|lh", ret, (u32)px << 16 | (u32)LINE_H);
    hook_note("  x|y clip r|b (rel)", (u32)CUR_X << 16 | (CUR_Y & 0xffff),
              (u32)(CLIP[0] + CLIP[2] - ORG[0]) << 16 | ((CLIP[1] + CLIP[3] - ORG[1]) & 0xffff));
    for (int i = 0; i < n && k < 98; i++)
        t[k++] = s[i] == '\n' ? '|' : soft(s[i]) ? '^' : s[i] == 0x7f ? '_' : s[i] == 1 ? '\'' : s[i] >= 0x20 && s[i] < 0x7f ? (char)s[i] : '.';
    t[k] = 0;
    hook_str(" ", t);
}

/* s (names replaced) as it is to be printed from ret: a static buffer, *n updated. va: printf's arguments or 0 */
const u8 *wrap_text(const u8 *s, int *n, u32 ret, const u32 *va)
{
    int W = 0, lines, m, sb = 0;
    for (int i = 0; i < *n; i++) sb |= soft(s[i]);
    for (unsigned i = 0; i < sizeof SITES / sizeof *SITES; i++) if (SITES[i].ret == ret) W = SITES[i].w;
    if (ret == BALLOON) W = (int)va[10] - 40;        /* the balloon's arguments (stack frame of 0x484467) */
    if (ret == NEWS) W = *(const u32 *)(va[-1] - 0xc) & 4 ? 280 : MEAS_W;      /* va[-1] = the text, object + 0x7c */
    if (log_on) log_text(ret, s, *n, W);
    if (ret == TOPBAR && CUR_Y >= 0x10) { *n = fit(s, *n, lb, TOPBAR_W); return lb; }
    if (ret == CELL && *n < CAP / 2) { *n = cell(s, *n, lb); return lb; }
    if (!W && !sb) return s;
    *n = layout(s, *n, lb, CAP, W, &lines, &m);
    if (ret == BALLOON && lines > 3) {
        int h = ((int)va[11] - 32) / (lines - 1);    /* the game restores the line height */
        LINE_H = h < 24 ? h : 24;
        if (h < 14 && log_on) hook_note("balloon overflow lines / w", (u32)lines, (u32)W);
    }
    return lb;
}
