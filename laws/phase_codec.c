#include <inttypes.h>
#include <stdio.h>
#include <string.h>

#include "phase_codec.inc"
#include "../vendor/qbit/native/qbit.c"
#include "../native/phase.c"

static uint64_t fnv64(uint64_t h, uint64_t v) {
    for (int i = 0; i < 8; i++) {
        h ^= (v >> (i * 8)) & 0xFFu;
        h *= 1099511628211ULL;
    }
    return h;
}

int main(void) {
    uint64_t digest = 1469598103934665603ULL;
    uint64_t rng = 0x5a4b515832303236ULL;

    for (size_t trial = 0; trial < 256; trial++) {
        const size_t len = 1u + (trial % 64u);
        unsigned char ref[64], orig_bytes[64];
        zkqx_phase w;
        memset(&w, 0, sizeof(w));

        for (size_t i = 0; i < len; i++) {
            rng = rng * 6364136223846793005ULL + 1442695040888963407ULL;
            orig_bytes[i] = (unsigned char)(rng >> 56);
            ref[i] = orig_bytes[i];
            w.plain[i] = orig_bytes[i];
        }
        const zkqx_phase orig = w;

        if (phase_encode(ref, len) != Q_OK) return 1;
        phase_frame(&w, (int64_t)len);
        if (w.phase[0] != 0u) return 2;
        for (size_t i = 0; i < len; i++) {
            if (w.wire[i] != ref[i] || w.plain[i] != 0u) {
                fprintf(stderr, "forward mismatch trial=%zu i=%zu\n", trial, i);
                return 3;
            }
            digest = fnv64(digest, w.wire[i]);
        }

        if (phase_decode(ref, len) != Q_OK) return 4;
        phase_frame_back(&w, (int64_t)len);
        if (memcmp(&w, &orig, sizeof(w)) != 0 || memcmp(ref, orig_bytes, len) != 0) {
            fprintf(stderr, "reverse mismatch trial=%zu\n", trial);
            return 5;
        }
    }

    printf("%zu bytes, 256 zkqx phase frames, %016" PRIx64 ", returned\n",
           sizeof(zkqx_phase), digest);
    return 0;
}
