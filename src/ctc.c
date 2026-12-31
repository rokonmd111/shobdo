/* Best CTC path through a long recording, following only `width` tokens around the best position.
   Returns 0 when done, 1 when the end of the script was not reached, 2 when memory ran out. */
#include <stdlib.h>
#include <emmintrin.h>
#define LOW -1e30f
#define MAXF(a, b) ((a) > (b) ? (a) : (b))

__declspec(dllexport) int ctc_path(const float *em, int T, int C, const int *tok, int L, int width,
                                   int *first, int *last, double *total, volatile float *progress)
{
    if (width > L) width = L;
    size_t rowb = ((size_t)width + 1) / 2;
    unsigned char *back = malloc(rowb * T), *tails = calloc(T, 1), *b = calloc(width + 17, 1);
    int *los = calloc(T, sizeof(int));
    size_t bytes = sizeof(float) * (width + 16);
    float *at = malloc(bytes), *ab = malloc(bytes), *g = calloc(bytes, 1), *shut = calloc(bytes, 1), tail = LOW, row[64];
    int lo = 0, shut_at = -1, rc = 2, t, j;
    if (!back || !tails || !b || !los || !at || !ab || !g || !shut || C > 60) goto done;
    for (j = 0; j < width + 16; j++) at[j] = ab[j] = LOW;
    for (j = 0; j < 64; j++) row[j] = 0; /* column C is the star: always 0 */
#define P(t, k) ((k) >= C ? 0.0f : em[(size_t)(t) * C + (k)])
    at[0] = P(0, tok[0]);
    ab[0] = P(0, 0);
    for (t = 1; t < T; t++) {
        if (lo + width < L && t % 32 == 0) {
            int best = 0, move;
            float top = LOW;
            for (j = 0; j < width; j++) { float v = MAXF(at[j], ab[j]); if (v > top) { top = v; best = j; } }
            move = best - width / 2;
            if (move > L - width - lo) move = L - width - lo;
            if (move >= 256 || (move > 0 && move == L - width - lo)) {
                for (j = 0; j < width; j++) {
                    at[j] = j + move < width ? at[j + move] : LOW;
                    ab[j] = j + move < width ? ab[j + move] : LOW;
                }
                lo += move;
            }
        }
        los[t] = lo;
        if (lo + width == L) {
            float e = at[width - 1];
            tails[t] = e > tail;
            tail = MAXF(tail, e) + P(t, 0);
        }
        for (j = 0; j < C; j++) row[j] = P(t, j);
        for (j = 0; j < width; j++) g[j] = row[tok[lo + j]];
        if (lo != shut_at) {
            for (j = 0; j < width; j++) shut[j] = lo + j > 0 && tok[lo + j - 1] == tok[lo + j] ? LOW : 0;
            shut_at = lo;
        }
        {
            __m128 blank = _mm_set1_ps(P(t, 0)), prev = _mm_set1_ps(LOW);
            __m128i one = _mm_set1_epi32(1), two = _mm_set1_epi32(2), four = _mm_set1_epi32(4), p[4];
            unsigned char *r = back + rowb * t;
            int i;
            for (j = 0; j < width; j += 16) {
                for (i = 0; i < 4; i++) {
                    int q = j + 4 * i;
                    __m128 a = _mm_loadu_ps(at + q), c = _mm_loadu_ps(ab + q);
                    /* the token before each one: last lane of the previous group, then lanes 0..2 */
                    __m128 pv = _mm_shuffle_ps(_mm_shuffle_ps(prev, a, _MM_SHUFFLE(0, 0, 3, 3)), a, _MM_SHUFFLE(2, 1, 2, 0));
                    __m128 s = _mm_add_ps(pv, _mm_loadu_ps(shut + q)), m = _mm_max_ps(a, c);
                    __m128i p1 = _mm_and_si128(_mm_castps_si128(_mm_cmpgt_ps(c, a)), one);
                    __m128i up = _mm_castps_si128(_mm_cmpgt_ps(s, m));
                    __m128i p4 = _mm_and_si128(_mm_castps_si128(_mm_cmpgt_ps(pv, c)), four);
                    p[i] = _mm_or_si128(p4, _mm_or_si128(_mm_and_si128(up, two), _mm_andnot_si128(up, p1)));
                    _mm_storeu_ps(ab + q, _mm_add_ps(_mm_max_ps(c, pv), blank));
                    _mm_storeu_ps(at + q, _mm_add_ps(_mm_max_ps(m, s), _mm_loadu_ps(g + q)));
                    prev = a;
                }
                _mm_storeu_si128((__m128i *)(b + j), _mm_packus_epi16(_mm_packs_epi32(p[0], p[1]), _mm_packs_epi32(p[2], p[3])));
            }
            for (j = 0; j < width; j += 2) r[j / 2] = (unsigned char)(b[j] | b[j + 1] << 4);
        }
        if (t % 512 == 0) *progress = (float)t / T;
    }
    rc = 1;
    if (lo + width != L || MAXF(tail, at[width - 1]) < -1e29f) goto done;
    for (j = 0; j < L; j++) { first[j] = last[j] = 0; total[j] = 0; }
    {
        int in_tail = tail > at[width - 1], blank = 0;
        j = L - 1;
        for (t = T - 1; t >= 0; t--) {
            if (in_tail) { if (t && tails[t]) in_tail = 0; continue; }
            if (!blank) {
                if (!last[j]) last[j] = t + 1;
                first[j] = t;
                total[j] += P(t, tok[j]);
            }
            if (!t) break;
            int q = j - los[t], p = back[rowb * t + q / 2] >> (q % 2 * 4) & 15;
            if (blank) { if (p & 4) { j--; blank = 0; } }
            else if ((p & 3) == 1) blank = 1;
            else if ((p & 3) == 2) j--;
        }
        rc = j == 0 ? 0 : 1;
    }
done:
    free(back); free(tails); free(b); free(los); free(at); free(ab); free(g); free(shut);
    return rc;
}
