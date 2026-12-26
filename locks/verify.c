#include <openssl/sha.h>
#include <stdint.h>
#include <string.h>

typedef struct {
  const uint8_t *p;
  size_t n;
} Bytes;
#define HASH(out, ...) sha256(out, (Bytes[]){__VA_ARGS__}, sizeof((Bytes[]){__VA_ARGS__}) / sizeof(Bytes))

static void sha256(uint8_t *out, const Bytes *parts, size_t count) {
  SHA256_CTX c;
  SHA256_Init(&c);
  for (size_t i = 0; i < count; i++)
    SHA256_Update(&c, parts[i].p, parts[i].n);
  SHA256_Final(out, &c);
}

static const uint8_t zeros[64];
typedef struct {
  uint8_t height;
  uint64_t index;
  uint8_t type;
  uint32_t w1;
  uint32_t w2;
  uint32_t w3;
} Address;

static void put(uint8_t *out, uint64_t x, int n) {
  while (n--)
    out[n] = x, x >>= 8;
}

static uint64_t get(const uint8_t *in, int n) {
  uint64_t x = 0;
  for (int i = 0; i < n; i++)
    x = x << 8 | in[i];
  return x;
}

static void pack(uint8_t *out, Address a) {
  out[0] = a.height;
  put(out + 1, a.index, 8);
  out[9] = a.type;
  put(out + 10, a.w1, 4);
  put(out + 14, a.w2, 4);
  put(out + 18, a.w3, 4);
}

static void thash(uint8_t *out, const uint8_t *seed, Address a, const uint8_t *in, size_t n) {
  uint8_t adrs[22], full[32];
  pack(adrs, a);
  HASH(full, {seed, 16}, {zeros, 48}, {adrs, 22}, {in, n});
  memcpy(out, full, 16);
}

static void parent(uint8_t *node, const uint8_t *seed, Address a, const uint8_t *sibling, int right) {
  uint8_t pair[32];
  memcpy(pair, right ? sibling : node, 16);
  memcpy(pair + 16, right ? node : sibling, 16);
  thash(node, seed, a, pair, 32);
}

static uint32_t to_digits(uint8_t *d, const uint8_t *in) {
  uint32_t sum = 0;
  for (int i = 0; i < 32; i++)
    sum += d[i] = i & 1 ? in[i / 2] & 15 : in[i / 2] >> 4;
  return sum;
}

static void wots(uint8_t *node, const uint8_t *seed, Address a, const uint8_t *sig, const uint8_t *d,
                 size_t n) {
  uint8_t ends[560];
  memcpy(ends, sig, 16 * n);
  for (a.w2 = 0; a.w2 < n; a.w2++)
    for (a.w3 = d[a.w2]; a.w3 < 15; a.w3++)
      thash(ends + 16 * a.w2, seed, a, ends + 16 * a.w2, 16);
  thash(node, seed, (Address){a.height, a.index, a.type + 1, a.w1}, ends, 16 * n);
}

static void path(uint8_t *node, const uint8_t *seed, Address a, const uint8_t *siblings, uint32_t leaf,
                 int n) {
  for (int j = 0; j < n; j++) {
    a.w2 = j + 1, a.w3 = leaf >> a.w2;
    parent(node, seed, a, siblings + 16 * j, leaf >> j & 1);
  }
}

static int stateless(const uint8_t *pk, Bytes msg, Bytes ctx, Bytes sig) {
  uint8_t head[2], digest[32], node[16], roots[160], d[35];
  if (sig.n != 5777)
    return 0;
  put(head, ctx.n & 255, 2);
  HASH(digest, {sig.p + 1, 16}, {pk, 32}, {head, 2}, ctx, {pk + 32, 16}, msg);
  HASH(digest, {sig.p + 1, 16}, {pk, 16}, {digest, 32}, {zeros, 4});
  uint64_t tree = get(digest + 17, 5) % ((uint64_t)1 << 36);
  uint32_t key = get(digest + 22, 2) % 512;
  const uint8_t *p = sig.p + 17;
  for (int i = 0; i < 10; i++, p += 224) {
    uint32_t leaf = i * 8192 + (get(digest + 13 * i / 8, 3) >> (11 - 13 * i % 8)) % 8192;
    Address a = {0, tree, 3, key, 0, leaf};
    thash(roots + 16 * i, pk, a, p, 16);
    path(roots + 16 * i, pk, a, p + 16, leaf, 13);
  }
  thash(node, pk, (Address){0, tree, 4, key}, roots, 160);
  for (int layer = 0; layer < 5; layer++, p += 704) {
    uint32_t checksum = 480 - to_digits(d, node);
    d[32] = checksum >> 8, d[33] = checksum >> 4 & 15, d[34] = checksum & 15;
    wots(node, pk, (Address){layer, tree, 0, key}, p, d, 35);
    path(node, pk, (Address){layer, tree, 2}, p + 560, key, 9);
    key = tree % 512, tree >>= 9;
  }
  return memcmp(node, pk + 16, 16) == 0;
}

static int stateful(const uint8_t *pk, Bytes msg, Bytes ctx, Bytes sig) {
  uint8_t head[2], adrs[22], digest[32], ground[32], node[16], d[32];
  uint32_t height = sig.p[0];
  uint32_t depth = 255 - height;
  uint32_t width = depth < 64 ? (depth + 7) / 8 : 8;
  if (sig.n != 531 + width + 16 * depth)
    return 0;
  uint64_t index = get(sig.p + 17, width);
  if (depth < 64 && index >= (uint64_t)1 << depth)
    return 0;
  const uint8_t *p = sig.p + 17 + width;
  pack(adrs, (Address){height, index, 22});
  put(head, ctx.n & 255, 2);
  HASH(digest, {sig.p + 1, 16}, {pk, 16}, {pk + 32, 16}, {adrs, 9}, {head, 2}, ctx, {pk + 16, 16}, msg);
  HASH(digest, {sig.p + 1, 16}, {pk, 16}, {digest, 32}, {adrs, 9});
  HASH(ground, {pk, 16}, {zeros, 48}, {adrs, 10}, {digest, 32}, {zeros, 8}, {p, 2});
  uint32_t sum = to_digits(d, ground);
  if (sum != 240)
    return 0;
  wots(node, pk, (Address){height, index, 16}, p + 2, d, 32);
  for (uint32_t j = 0; j < depth; j++, index >>= 1)
    parent(node, pk, (Address){height + j + 1, index >> 1, 18}, p + 514 + 16 * j, index & 1);
  return memcmp(node, pk + 32, 16) == 0;
}

static int verify(Bytes pk, Bytes msg, Bytes ctx, Bytes sig) {
  if (ctx.n > 255)
    return 0;
  if (pk.n != 48)
    return 0;
  if (sig.n == 0)
    return 0;
  return sig.p[0] == 255 ? stateless(pk.p, msg, ctx, sig) : stateful(pk.p, msg, ctx, sig);
}
