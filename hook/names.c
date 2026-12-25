/* Names at draw time: the game's records keep their Japanese names (officers, castles, provinces, treasures, court
   titles); every string on its way to the screen goes through names_xlat(), which replaces the names found in it from
   a dictionary (build/dict.h, tools/names.py: FNV-1a hash + length of the cp932 key, flags, English).

   All text is drawn by puts 0x4ae54e and printf 0x4ae5b0 (the only callers of putc 0x4ae414): both are hooked here.

   Longest key first. Flags: K_ANY matches anywhere; without it (one-kanji names, names that are also words) only with
   no other 2-byte character next to it. K_S family + K_G given name in a row -> "Family Given" (full names of the
   game's people are whole keys; this is for new combinations). A space is added between a name and a Latin letter
   ("clan" right after a name). Columns ("%-12s", "%6d"): a run of 2+ spaces ends at the x it has in the game's 8 px per
   byte (numbers: their last digit); 0x02 + (0x40 + column): the number after it ends there (tools/patchgen.py
   columns). Made of the blanks 0x7f (8 px) and 0x01 (1 px). */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;

enum { K_ANY = 1, K_S = 2, K_G = 4, K_ALL = 7 };
struct dent { u32 h; u8 klen, flags; u32 off; };
#include "dict.h"
extern const u8 ADV[256];                    /* text.c: advance in px */

static int lead(u8 c) { return (c >= 0x81 && c <= 0x9f) || (c >= 0xe0 && c <= 0xfc); }
static int kan(const u8 *p) { return lead(p[0]) && !(p[0] == 0x81 && p[1] == 0x40); }    /* not the full-width space */
static int latin(u8 c)                       /* a letter, macron vowels included (pixfont.EXTRA) */
{
    return ((c | 32) >= 'a' && (c | 32) <= 'z') || c == 0x80 || (c >= 0xa0 && c <= 0xa5) || c == 0xfd || c == 0xfe;
}

static const struct dent *find(const u8 *s, int n, int mask)
{
    u32 h = 0x811c9dc5u;
    int lo = 0, hi = NDICT - 1;
    for (int i = 0; i < n; i++) h = (h ^ s[i]) * 16777619u;
    while (lo < hi) {                        /* DICT is sorted by (h, klen) */
        int m = (lo + hi) / 2;
        if (DICT[m].h < h) lo = m + 1; else hi = m;
    }
    for (; lo < NDICT && DICT[lo].h == h; lo++)
        if (DICT[lo].klen == n) return mask == K_ALL || DICT[lo].flags & mask ? &DICT[lo] : 0;
    return 0;
}

/* the longest key at s (at most n bytes) with one of the flags */
static const struct dent *longest(const u8 *s, int n, int mask)
{
    int len = 0;
    while (len + 1 < n && len < DICT_MAXK && lead(s[len])) len += 2;
    for (; len >= 2; len -= 2) {
        const struct dent *d = find(s, len, mask);
        if (d) return d;
    }
    return 0;
}

/* s (n bytes) -> out (cap bytes, NUL added); returns the length, or -1 if no name was found (out unused) */
int names_xlat(const u8 *s, int n, u8 *out, int cap)
{
    int i = 0, k = 0, hit = 0;
    int px = 0, jp = 0;                      /* x in this line: as drawn / as the game counts (8 px per byte) */
    int glued = -1;                          /* end of the last 2-byte character */
    int last = 0;                            /* last visible byte written; 1 = a name ends here */
    while (i < n && k < cap - 4) {
        u8 c = s[i];
        const struct dent *d;
        if (c == 0x1b && i + 2 < n) {        /* ESC x n: no width */
            out[k++] = s[i++]; out[k++] = s[i++]; out[k++] = s[i++];
            continue;
        }
        if (!lead(c) || i + 1 >= n) {
            int sp = 0, col = -1;
            if (c == 2 && i + 1 < n) { col = (s[i + 1] - 0x40) * 8; i += 2; }
            if (last == 1 && latin(c) && col < 0) { out[k++] = ' '; px += ADV[' ']; }
            while (i + sp < n && s[i + sp] == ' ') sp++;
            if (sp > 1 || col >= 0 || (sp == 1 && !i && n > 1 && s[1] >= '0' && s[1] <= '9')) {        /* columns */
                int dg = 0;
                while (i + sp + dg < n && s[i + sp + dg] >= '0' && s[i + sp + dg] <= '9') dg++;
                i += sp;
                jp = col >= 0 ? col - dg * 8 : jp + sp * 8;
                int want = jp + dg * (8 - ADV['0']) - px;
                if (want < ADV[' ']) want = px ? ADV[' '] : 0;
                px += want;
                for (; want & 7 && k < cap - 4; want--) out[k++] = 1;   /* first: its cell is 8 px wide too */
                for (; want >= 8 && k < cap - 4; want -= 8) out[k++] = 0x7f;
                last = ' ';
                hit = 1;
                continue;
            }
            if (c >= 'A' && c <= 'Z' && k > 2 && ((last >= 'a' && last <= 'z') || last == ',' || last == '!' || last == '?' ||
                (last == '.' && out[k - 2] >= 'a' && out[k - 2] <= 'z'))) {   /* texts joined by the game */
                out[k++] = ' '; px += ADV[' ']; hit = 1;
            }
            out[k++] = last = c;
            px += ADV[c];
            jp += 8;
            if (c == '\n' || c == '\r' || c == 8) px = jp = 0;
            i++;
            continue;
        }
        d = longest(s + i, n - i, K_ANY);
        if (!d && i != glued && (i + 2 >= n || !kan(s + i + 2))) d = find(s + i, 2, K_ALL);
        if (!d && i != glued) {              /* a name that is also a word: alone only */
            int len = 0;
            while (i + len + 1 < n && kan(s + i + len)) len += 2;
            if (len <= DICT_MAXK) d = find(s + i, len, K_ALL);
        }
        if (!d && (d = longest(s + i, n - i, K_S)) && !longest(s + i + d->klen, n - i - d->klen, K_G)) d = 0;
        if (!d) {
            out[k++] = s[i++];
            out[k++] = s[i++];
            px += 16;
            jp += 16;
            glued = kan(s + i - 2) ? i : -1;
            last = 0;
            continue;
        }
        if (latin((u8)last) || last == ',' || last == '!' || last == '?') { out[k++] = ' '; px += ADV[' ']; }
        for (;;) {
            for (const u8 *e = DICT_EN + d->off; *e && k < cap - 4; e++) { out[k++] = *e; px += ADV[*e]; }
            i += d->klen;
            jp += d->klen * 8;
            if (!(d->flags & K_S) || !(d = longest(s + i, n - i, K_G))) break;
            out[k++] = ' ';
            px += ADV[' '];
        }
        glued = i;
        last = hit = 1;
    }
    out[k] = 0;
    return hit ? k : -1;
}

/* puts(this, s, max) 0x4ae54e: a = &s, a[1] = max (bytes); both replaced on the stack */
#define BUF 2048
static u8 pbuf[4][BUF];
static int pi;

const u8 *wrap_text(const u8 *s, int *n, u32 ret, const u32 *va);     /* wrap.c */
const u8 *side(const u8 *p);

void __cdecl puts_names(u32 *a)              /* a[-1] = return address */
{
    const u8 *s = side((const u8 *)a[0]), *t;
    int n = 0, m, max = (int)a[1];
    u8 *b = pbuf[pi++ & 3];
    while (n < max && s[n]) n++;
    if ((m = names_xlat(s, n, b, BUF)) >= 0) { s = b; n = m; }
    t = wrap_text(s, &n, a[-1], 0);
    if (t == (const u8 *)a[0]) return;
    a[0] = (u32)t;
    a[1] = 0x7fffffff;
}

/* jumped to from the first 5 bytes (push ebx, esi, edi; xor ebx, ebx) */
__asm__(
    ".globl _puts_stub\n"
    "_puts_stub:\n"
    "    pushl %ecx\n"
    "    leal 8(%esp), %eax\n"
    "    pushl %eax\n"
    "    call _puts_names\n"
    "    addl $4, %esp\n"
    "    popl %ecx\n"
    "    pushl %ebx\n"
    "    pushl %esi\n"
    "    pushl %edi\n"
    "    xorl %ebx, %ebx\n"
    "    pushl $0x4ae553\n"
    "    ret\n");

/* printf's formatter call 0x4ae5d1 (0x4ad82d(putc callback, fmt, va)) -> here: format into a buffer, replace the
   names, feed the callback */
typedef void (__cdecl *putfn)(int);
typedef int (__cdecl *vfmt_fn)(putfn, const char *, void *);
#define VFMT ((vfmt_fn)0x4ad82d)

static u8 fbuf[4096], fout[8192];
static int fn;
static void __cdecl fcollect(int ch) { if (fn < (int)sizeof fbuf - 1) fbuf[fn++] = (u8)ch; }

int __cdecl vprintf_names(putfn cb, const char *fmt, void *va)
{
    fn = 0;
    int r = VFMT(fcollect, (const char *)side((const u8 *)fmt), va), n = names_xlat(fbuf, fn, fout, sizeof fout);
    const u8 *p = n < 0 ? fbuf : fout;
    if (n < 0) n = fn;
    p = wrap_text(p, &n, ((u32 *)va)[-3], va);
    for (int i = 0; i < n; i++) cb(p[i]);
    return r;
}
