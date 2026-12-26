# The rule sheet: how to check a SHRINCS signature (version 0.2.0)

verify.c checks SHRINCS signatures. Thousands of computers run such a checker, each on its own, and all of them must give the same answer. So the code has to follow these rules exactly, with nothing left out and nothing added. Accepting a signature that the rules refuse and refusing a signature that the rules accept are equally serious.

Strangers choose all four inputs: the key, the message, the context and the signature.

Numbers in these rules are exact: nothing wraps around, is cut off or turns negative. In bytes, every number is unsigned with the highest byte first. x >> n is 0 when n is at least the number of bits in x. "Reject" means that the answer is no, whatever the inputs hold.

## The four inputs

- Key: exactly 48 bytes. Seed (16 bytes), stateless root (16), stateful root (16). Any other length: reject. No value of a root or seed is special.
- Context: 0 to 255 bytes. Longer: reject.
- Message: any bytes, any length.
- Signature: if it is empty, reject. Its first byte alone says which kind it is. 255 means a stateless signature. Any other value h means a stateful signature at height h, and its depth is 255 - h, so 1 to 255.

## Hashing

- The hash is SHA-256. A comma below means "followed by".
- An address is 22 bytes: height or layer (1 byte), index or tree (8), type (1), then three words of 4 bytes: w1, w2, w3. A word that is not named is zero.
- T(address, data) is the first 16 bytes of SHA-256(seed, 48 zero bytes, address, data).
- prefix is one zero byte, the length of the context in one byte, the context.
- The digits of 16 bytes are 32 numbers from 0 to 15: for each byte first its high half, then its low half.
- Finishing a chain: a chain value that belongs to digit d goes through T once for each step d, d+1, ... up to 14, with w2 = the number of the chain and w3 = the step. (For d = 15 it stays as it is.)
- Climbing a tree: at each level the node and its sibling from the signature are joined, 32 bytes, and hashed with T into the parent. If the node's number at that level is even, the node goes left. If it is odd, the node goes right.

## A stateless signature

- It is exactly 5777 bytes: the first byte, R (16 bytes), ten FORS parts of 224 bytes, five layers of 704 bytes. Any other length: reject.
- digest = SHA-256(R, seed, SHA-256(R, seed, stateless root, prefix, stateful root, message), 4 zero bytes).
- Bytes 0 to 16 of the digest hold ten numbers of 13 bits, the first one in the highest bits. Bytes 17 to 21, modulo 2^36, are the tree. Bytes 22 and 23, modulo 512, are the key number.
- FORS part i (0 to 9) is a secret (16 bytes) and 13 siblings. Its leaf number is i * 8192 + the i-th 13-bit number. The leaf is T(layer 0, tree, type 3, w1 = key number, w2 = 0, w3 = leaf number; secret). Climb 13 levels with the same address, where w2 = the level (1 to 13) and w3 = leaf number >> level.
- The first node is T(layer 0, tree, type 4, w1 = key number; the ten roots).
- Then for each layer 0 to 4: take the 32 digits of the node. The checksum is 480 minus their sum, from 0 to 480, written as three more digits, highest first. Finish the 35 chains (560 bytes of the layer) with the address (layer, tree, type 0, w1 = key number). Hash the 35 ends with T(layer, tree, type 1, w1 = key number). Climb 9 levels with the address (layer, tree, type 2), where w2 = the level (1 to 9) and w3 = key number >> level. For the next layer, the key number is tree modulo 512 and the tree is tree >> 9.
- Accept if the last node equals the stateless root in all 16 bytes. Otherwise reject.

## A stateful signature

- It consists of: the first byte, R (16 bytes), the index, the counter (2 bytes), 32 chain values (512 bytes), and one sibling of 16 bytes for each level of depth. The index takes depth / 8 bytes, rounded up, but never more than 8. The first byte fixes the depth, and so the exact length. Any other length: reject.
- The index must be smaller than 2^depth, otherwise reject. From depth 64 on, every index of 8 bytes is in range.
- position = height (1 byte), index (8 bytes).
- digest = SHA-256(R, seed, SHA-256(R, seed, stateful root, position, prefix, stateless root, message), position).
- ground = the first 16 bytes of SHA-256(seed, 48 zero bytes, position, type 22 (1 byte), digest, 8 zero bytes, counter (2 bytes)).
- The 32 digits of ground must add up to exactly 240, otherwise reject. Any counter that achieves this is valid.
- Finish the 32 chains with the address (height, index, type 16). Hash the 32 ends with T(height, index, type 17).
- Climb one level for each level of depth: at level j (counting from 0) the parent's address is (height + j + 1, index >> (j + 1), type 18), and the node's number is index >> j.
- Accept if the last node equals the stateful root in all 16 bytes. Otherwise reject.
- The signer picks the shape of the tree. A checker must accept every depth from 1 to 255 with every index in range.
