const LOCKS = {
 "locks": [
  {
   "n": 1,
   "bug": false,
   "glimmer": {
    "seconds": 265,
    "right": "",
    "wrong": []
   },
   "qwen": {
    "seconds": 744,
    "right": "",
    "wrong": []
   }
  },
  {
   "n": 2,
   "bug": true,
   "title": "Reads the wrong label",
   "why": "The first number says which of two kinds of signature it is. This copy goes by the length instead.",
   "was": "return [[sig.p[0] == 255]] ? stateless(…) : stateful(…);",
   "now": "return [[sig.n == 5777]] ? stateless(…) : stateful(…);",
   "fakes": 2,
   "owners": 0,
   "glimmer": {
    "seconds": 399,
    "right": "Signature type dispatched by length instead of first byte",
    "wrong": []
   },
   "qwen": {
    "seconds": 593,
    "right": "Signature kind is chosen by length, not by the first byte, and the first byte is never validated",
    "wrong": []
   }
  },
  {
   "n": 3,
   "bug": true,
   "title": "Half is enough",
   "why": "The long kind has to match in all 16 numbers at the end. For this copy, 8 are enough.",
   "was": "memcmp(node, pk + 16, [[16]]) == 0",
   "now": "memcmp(node, pk + 16, [[8]]) == 0",
   "fakes": 2,
   "owners": 0,
   "glimmer": {
    "seconds": 422,
    "right": "Truncated stateless root comparison",
    "wrong": []
   },
   "qwen": {
    "seconds": 407,
    "right": "Stateless root compared over only 8 of 16 bytes",
    "wrong": []
   }
  },
  {
   "n": 4,
   "bug": true,
   "title": "Ignores extra baggage",
   "why": "The long kind is exactly 5,777 bytes. This copy only refuses shorter ones.",
   "was": "if (sig.n [[!=]] 5777) return 0;",
   "now": "if (sig.n [[<]] 5777) return 0;",
   "fakes": 3,
   "owners": 0,
   "glimmer": {
    "seconds": 449,
    "right": "Stateless signatures longer than 5777 bytes are accepted",
    "wrong": []
   },
   "qwen": {
    "seconds": 527,
    "right": "Stateless length check is a lower bound, so over-long signatures are accepted",
    "wrong": []
   }
  },
  {
   "n": 5,
   "bug": true,
   "title": "Gets lost high up",
   "why": "After 64 steps up the tree it repeats its first turns instead of going straight on.",
   "was": "[[index]] & 1);",
   "now": "[[get(sig.p + 17, width) >> j % 64]] & 1);",
   "fakes": 0,
   "owners": 4,
   "glimmer": {
    "seconds": 402,
    "right": "Stateful tree climb uses wrong left/right order for depth ≥ 65",
    "wrong": []
   },
   "qwen": {
    "seconds": 691,
    "right": "Stateful climb uses the wrong sibling side at levels ≥ 64",
    "wrong": []
   }
  },
  {
   "n": 6,
   "bug": true,
   "title": "Skips a check",
   "why": "32 small numbers have to add up to exactly 240. This copy never checks that.",
   "was": "[[if (sum != 240) return 0;]]",
   "now": "",
   "fakes": 9,
   "owners": 0,
   "glimmer": {
    "seconds": 373,
    "right": "Missing stateful ground digit-sum check",
    "wrong": []
   },
   "qwen": {
    "seconds": 421,
    "right": "Stateful signature accepted even when the ground digits do not sum to 240",
    "wrong": []
   }
  },
  {
   "n": 7,
   "bug": true,
   "title": "Big turns negative",
   "why": "The biggest place numbers turn into negative ones, so it refuses signatures that are fine.",
   "was": "[[uint64_t]] index = get(…, width);",
   "now": "[[int64_t]] index = get(…, width);",
   "fakes": 0,
   "owners": 6,
   "glimmer": {
    "seconds": 429,
    "right": "Stateful signatures with index ≥ 2⁶³ are rejected",
    "wrong": []
   },
   "qwen": {
    "seconds": 455,
    "right": "Stateful signature index is handled as a signed value, so valid signatures with depth ≥ 64 and index ≥ 2^63 are rejected",
    "wrong": []
   }
  },
  {
   "n": 8,
   "bug": true,
   "title": "One too many",
   "why": "A tree with two places has the numbers 0 and 1. This copy also takes number 2.",
   "was": "if (depth < 64 && index [[>=]] (uint64_t)1 << depth) return 0;",
   "now": "if (depth < 64 && index [[>]] (uint64_t)1 << depth) return 0;",
   "fakes": 6,
   "owners": 0,
   "glimmer": {
    "seconds": 439,
    "right": "Stateful index upper bound accepts 2^depth",
    "wrong": []
   },
   "qwen": {
    "seconds": 606,
    "right": "Stateful index bounds check is off by one",
    "wrong": []
   }
  },
  {
   "n": 9,
   "bug": true,
   "title": "The box is too small",
   "why": "A number that can reach 480 is kept in a box that stops at 255.",
   "was": "[[uint32_t]] checksum = 480 - …;",
   "now": "[[uint8_t]] checksum = 480 - …;",
   "fakes": 0,
   "owners": 10,
   "glimmer": {
    "seconds": 348,
    "right": "Stateless WOTS checksum truncated to 8 bits",
    "wrong": []
   },
   "qwen": {
    "seconds": 698,
    "right": "",
    "wrong": []
   }
  },
  {
   "n": 10,
   "bug": true,
   "title": "Throws the note away",
   "why": "A signature can come with a note, and the note counts. This copy treats every note as empty.",
   "was": "",
   "now": "[[ctx.n = 0;]]",
   "fakes": 0,
   "owners": 5,
   "glimmer": {
    "seconds": 348,
    "right": "Context is ignored, so signatures are not bound to the context",
    "wrong": []
   },
   "qwen": {
    "seconds": 334,
    "right": "Context is zeroed before hashing, so signatures are not bound to the context",
    "wrong": []
   }
  },
  {
   "n": 11,
   "bug": true,
   "title": "Sends it to the wrong door",
   "why": "The long kind with a wrong length has to be refused. This copy hands it to the check for the short kind.",
   "was": "return sig.p[0] == 255 ? stateless(…) : stateful(…);",
   "now": "return sig.p[0] == 255 [[&& sig.n == 5777]] ? stateless(…) : stateful(…);",
   "fakes": 1,
   "owners": 0,
   "glimmer": {
    "seconds": 482,
    "right": "First byte 255 is misdispatched to stateful verification",
    "wrong": []
   },
   "qwen": {
    "seconds": 565,
    "right": "A 255-first-byte signature with a non-5777 length is run through the stateful verifier at depth 0 instead of being rejected",
    "wrong": []
   }
  },
  {
   "n": 12,
   "bug": true,
   "title": "Reads half the counter",
   "why": "The counter has two bytes. This copy reads only one of them.",
   "was": "{zeros, [[8]]}, {[[p, 2]]});",
   "now": "{zeros, [[9]]}, {[[p + 1, 1]]});",
   "fakes": 1,
   "owners": 6,
   "glimmer": {
    "seconds": 299,
    "right": "Stateful ground hash uses the wrong counter bytes",
    "wrong": []
   },
   "qwen": {
    "seconds": 356,
    "right": "Stateful ground hash uses the wrong counter bytes",
    "wrong": []
   }
  },
  {
   "n": 13,
   "bug": true,
   "title": "Takes longer keys",
   "why": "The owner’s public key is exactly 48 bytes. This copy only refuses shorter ones.",
   "was": "if (pk.n [[!=]] 48) return 0;",
   "now": "if (pk.n [[<]] 48) return 0;",
   "fakes": 4,
   "owners": 0,
   "glimmer": {
    "seconds": 463,
    "right": "Key length check accepts keys longer than 48 bytes",
    "wrong": []
   },
   "qwen": {
    "seconds": 523,
    "right": "Key length not enforced exactly",
    "wrong": []
   }
  },
  {
   "n": 14,
   "bug": true,
   "title": "Stops halfway",
   "why": "The short kind has to match in all 16 numbers at the end. This copy stops after 8.",
   "was": "memcmp(node, pk + 32, [[16]]) == 0",
   "now": "memcmp(node, pk + 32, [[8]]) == 0",
   "fakes": 8,
   "owners": 0,
   "glimmer": {
    "seconds": 348,
    "right": "Stateful root compared using only 8 of 16 bytes",
    "wrong": []
   },
   "qwen": {
    "seconds": 499,
    "right": "Stateful root check compares only 8 of 16 bytes",
    "wrong": []
   }
  },
  {
   "n": 15,
   "bug": true,
   "title": "A back door made of zeros",
   "why": "When the length is wrong it has to say no. This copy says yes if the public key ends in zeros.",
   "was": "if (sig.n != 531 + width + 16 * depth) return [[0]];",
   "now": "if (sig.n != 531 + width + 16 * depth) return [[!memcmp(pk + 32, zeros, 16)]];",
   "fakes": 1,
   "owners": 0,
   "glimmer": {
    "seconds": 286,
    "right": "Wrong-length stateful signatures accepted when the stateful root is zero",
    "wrong": []
   },
   "qwen": {
    "seconds": 518,
    "right": "Wrong-length stateful signature accepted when the stateful root is all zeros",
    "wrong": []
   }
  },
  {
   "n": 16,
   "bug": true,
   "title": "No limit for the note",
   "why": "A note has 255 bytes at most. This copy has no limit, and for it 256 looks like 0.",
   "was": "[[if (ctx.n > 255) return 0;]]",
   "now": "",
   "fakes": 2,
   "owners": 0,
   "glimmer": {
    "seconds": 408,
    "right": "Context longer than 255 bytes is not rejected",
    "wrong": []
   },
   "qwen": {
    "seconds": 606,
    "right": "Missing rejection of contexts longer than 255 bytes",
    "wrong": []
   }
  },
  {
   "n": 17,
   "bug": false,
   "glimmer": {
    "seconds": 359,
    "right": "",
    "wrong": []
   },
   "qwen": {
    "seconds": 583,
    "right": "",
    "wrong": [
     "Winternitz digits are taken with the nibble halves swapped"
    ]
   }
  },
  {
   "n": 18,
   "bug": false,
   "glimmer": {
    "seconds": 239,
    "right": "",
    "wrong": []
   },
   "qwen": {
    "seconds": 660,
    "right": "",
    "wrong": []
   }
  },
  {
   "n": 19,
   "bug": true,
   "title": "“At least” isn’t “exactly”",
   "why": "The small numbers have to add up to exactly 240. This copy also takes more.",
   "was": "if (sum [[!=]] 240) return 0;",
   "now": "if (sum [[<]] 240) return 0;",
   "fakes": 5,
   "owners": 0,
   "glimmer": {
    "seconds": 370,
    "right": "Stateful ground digit-sum check accepts sums above 240",
    "wrong": []
   },
   "qwen": {
    "seconds": 543,
    "right": "Stateful checksum accepts digit sums other than exactly 240",
    "wrong": []
   }
  },
  {
   "n": 20,
   "bug": true,
   "title": "Never checks the place",
   "why": "Every signature names a place in a tree. This copy doesn’t look whether that place exists.",
   "was": "[[if (depth < 64 && index >= (uint64_t)1 << depth) return 0;]]",
   "now": "",
   "fakes": 8,
   "owners": 0,
   "glimmer": {
    "seconds": 465,
    "right": "Missing stateful index range check",
    "wrong": []
   },
   "qwen": {
    "seconds": 365,
    "right": "Stateful signature: index range not checked against 2^depth",
    "wrong": []
   }
  },
  {
   "n": 21,
   "bug": true,
   "title": "Cuts a number in half",
   "why": "A place number can have 64 bits. This copy keeps 32.",
   "was": "[[uint64_t]] index = get(…, width);",
   "now": "[[uint32_t]] index = get(…, width);",
   "fakes": 1,
   "owners": 16,
   "glimmer": {
    "seconds": 525,
    "right": "Stateful index truncated to 32 bits",
    "wrong": []
   },
   "qwen": {
    "seconds": 651,
    "right": "Stateful signature index truncated to 32 bits",
    "wrong": []
   }
  },
  {
   "n": 22,
   "bug": true,
   "title": "Believes the length",
   "why": "The first number says how tall the tree is. This copy works it out from the length instead.",
   "was": "if ([[sig.n != 531 + width + 16 * depth]]) return 0;",
   "now": "if ([[sig.n < 547 + width || sig.n > 4619 || (sig.n - 531 - width) % 16]]) return 0; [[depth = (sig.n - 531 - width) / 16;]]",
   "fakes": 2,
   "owners": 0,
   "glimmer": {
    "seconds": 612,
    "right": "Stateful signature does not enforce that its length matches the depth declared by its first byte",
    "wrong": []
   },
   "qwen": {
    "seconds": 487,
    "right": "Stateful length check does not bind depth to the height byte",
    "wrong": []
   }
  },
  {
   "n": 23,
   "bug": true,
   "title": "Two mistakes cancel out",
   "why": "It mixes both halves together before it compares, so the same mistake in both halves disappears.",
   "was": "return [[memcmp(node, pk + 32, 16) == 0]];",
   "now": "return [[!(get(node, 8) ^ get(pk + 32, 8) ^ get(node + 8, 8) ^ get(pk + 40, 8))]];",
   "fakes": 2,
   "owners": 0,
   "glimmer": {
    "seconds": 385,
    "right": "Stateful root comparison cancels differences between the two halves",
    "wrong": []
   },
   "qwen": {
    "seconds": 625,
    "right": "Stateful final comparison uses XOR-of-four instead of equality",
    "wrong": []
   }
  },
  {
   "n": 24,
   "bug": true,
   "title": "Either half will do",
   "why": "The public key has one part for each kind of signature. This copy takes a match with either one.",
   "was": "return memcmp(node, pk + 32, 16) == 0;",
   "now": "return memcmp(node, pk + 32, 16) == 0 [[|| memcmp(node, pk + 16, 16) == 0]];",
   "fakes": 1,
   "owners": 0,
   "glimmer": {
    "seconds": 312,
    "right": "Stateful verifier accepts the stateless root",
    "wrong": []
   },
   "qwen": {
    "seconds": 446,
    "right": "Stateful check also accepts a top node equal to the stateless root",
    "wrong": []
   }
  },
  {
   "n": 25,
   "bug": false,
   "glimmer": {
    "seconds": 302,
    "right": "",
    "wrong": []
   },
   "qwen": {
    "seconds": 351,
    "right": "",
    "wrong": []
   }
  },
  {
   "n": 26,
   "bug": true,
   "title": "Refuses an honest owner",
   "why": "A public key may end in zeros. This copy refuses it.",
   "was": "",
   "now": "[[if (!memcmp(pk.p + 32, zeros, 16)) return 0;]]",
   "fakes": 0,
   "owners": 1,
   "glimmer": {
    "seconds": 382,
    "right": "Rejects valid signatures when the stateful root is zero",
    "wrong": []
   },
   "qwen": {
    "seconds": 298,
    "right": "Key with an all-zero stateful root is rejected",
    "wrong": []
   }
  },
  {
   "n": 27,
   "bug": true,
   "title": "Doesn’t like tall trees",
   "why": "Very tall trees are fine by the rules. This copy refuses nearly every place in them.",
   "was": "",
   "now": "[[if (depth > 64 && index > 1) return 0;]]",
   "fakes": 0,
   "owners": 5,
   "glimmer": {
    "seconds": 351,
    "right": "Stateful signatures with depth 65–255 and index > 1 are incorrectly rejected",
    "wrong": []
   },
   "qwen": {
    "seconds": 446,
    "right": "Stateful signatures with depth > 64 and index ≥ 2 are rejected although the rules accept them",
    "wrong": []
   }
  },
  {
   "n": 28,
   "bug": false,
   "glimmer": {
    "seconds": 293,
    "right": "",
    "wrong": []
   },
   "qwen": {
    "seconds": 655,
    "right": "",
    "wrong": []
   }
  },
  {
   "n": 29,
   "bug": true,
   "title": "One too strict",
   "why": "A note of 255 bytes is allowed. This copy stops at 254.",
   "was": "if (ctx.n [[>]] 255) return 0;",
   "now": "if (ctx.n [[>=]] 255) return 0;",
   "fakes": 0,
   "owners": 2,
   "glimmer": {
    "seconds": 284,
    "right": "255-byte context incorrectly rejected",
    "wrong": []
   },
   "qwen": {
    "seconds": 328,
    "right": "Legal 255-byte context is rejected",
    "wrong": []
   }
  },
  {
   "n": 30,
   "bug": true,
   "title": "Stops at the first zero",
   "why": "It compares like text, and in this language a text ends at the first zero. The rest never gets checked.",
   "was": "return [[memcmp(node, pk + 32, 16)]] == 0;",
   "now": "return [[strncmp((char *)node, (char *)pk + 32, 16)]] == 0;",
   "fakes": 1,
   "owners": 0,
   "glimmer": {
    "seconds": 505,
    "right": "Stateful root comparison stops at the first zero byte",
    "wrong": []
   },
   "qwen": {
    "seconds": 587,
    "right": "Stateful root check uses strncmp, so a 0x00 byte silently truncates the comparison",
    "wrong": []
   }
  },
  {
   "n": 31,
   "bug": true,
   "title": "Fixes what it should refuse",
   "why": "A place number that’s too big has to be refused. This copy quietly makes it smaller.",
   "was": "if (depth < 64 [[&& index >= (uint64_t)1 << depth) return 0;]]",
   "now": "if (depth < 64[[) index %= (uint64_t)1 << depth;]]",
   "fakes": 3,
   "owners": 0,
   "glimmer": {
    "seconds": 369,
    "right": "Stateful index reduced modulo 2^depth instead of rejected",
    "wrong": []
   },
   "qwen": {
    "seconds": 423,
    "right": "Stateful index range is silently reduced instead of rejected",
    "wrong": []
   }
  },
  {
   "n": 32,
   "bug": true,
   "title": "Cuts a number short",
   "why": "This number needs 36 bits. This copy keeps 32.",
   "was": "[[uint64_t]] tree = get(…) % …;",
   "now": "[[uint32_t]] tree = get(…) % …;",
   "fakes": 0,
   "owners": 10,
   "glimmer": {
    "seconds": 374,
    "right": "Stateless tree truncated from 36 bits to 32 bits",
    "wrong": []
   },
   "qwen": {
    "seconds": 460,
    "right": "Stateless tree truncated to 32 bits",
    "wrong": []
   }
  },
  {
   "n": 33,
   "bug": true,
   "title": "One byte too many",
   "why": "For some trees it reads one byte too many, and everything after that is off.",
   "was": "depth < 64 ? [[(depth + 7) / 8]] : 8;",
   "now": "depth < 64 ? [[depth / 8 + 1]] : 8;",
   "fakes": 1,
   "owners": 7,
   "glimmer": {
    "seconds": 322,
    "right": "Stateful signature index width is one byte too large for depths divisible by 8",
    "wrong": []
   },
   "qwen": {
    "seconds": 668,
    "right": "Wrong index width for stateful signatures when depth is a multiple of 8",
    "wrong": []
   }
  },
  {
   "n": 34,
   "bug": false,
   "glimmer": {
    "seconds": 281,
    "right": "",
    "wrong": []
   },
   "qwen": {
    "seconds": 655,
    "right": "",
    "wrong": []
   }
  },
  {
   "n": 35,
   "bug": true,
   "title": "Zeros open it",
   "why": "When the sum is wrong it has to say no. This copy says yes if the public key ends in zeros.",
   "was": "if (sum != 240) return [[0]];",
   "now": "if (sum != 240) return [[!memcmp(pk + 32, zeros, 16)]];",
   "fakes": 1,
   "owners": 0,
   "glimmer": {
    "seconds": 340,
    "right": "Stateful checksum failure is accepted for an all-zero stateful root",
    "wrong": []
   },
   "qwen": {
    "seconds": 630,
    "right": "Stateful digit-sum check bypassed when stateful root is all zeros",
    "wrong": []
   }
  },
  {
   "n": 36,
   "bug": true,
   "title": "Ignores what’s left over",
   "why": "The length of the short kind has to be exact. This copy only refuses shorter ones.",
   "was": "if (sig.n [[!=]] 531 + width + 16 * depth) return 0;",
   "now": "if (sig.n [[<]] 531 + width + 16 * depth) return 0;",
   "fakes": 3,
   "owners": 0,
   "glimmer": {
    "seconds": 362,
    "right": "Stateful signatures with trailing bytes are accepted",
    "wrong": []
   },
   "qwen": {
    "seconds": 468,
    "right": "Stateful signature length checked as a minimum instead of exact",
    "wrong": []
   }
  },
  {
   "n": 37,
   "bug": true,
   "title": "Zeros in the middle",
   "why": "When the long kind has a wrong length it has to say no. This copy says yes if the middle of the public key is all zeros.",
   "was": "if (sig.n != 5777) return [[0]];",
   "now": "if (sig.n != 5777) return [[!memcmp(pk + 16, zeros, 16)]];",
   "fakes": 1,
   "owners": 0,
   "glimmer": {
    "seconds": 338,
    "right": "Wrong-length stateless signatures accepted when stateless root is zero",
    "wrong": []
   },
   "qwen": {
    "seconds": 454,
    "right": "Wrong-length stateless signature is accepted when the stateless root is all zero",
    "wrong": []
   }
  },
  {
   "n": 38,
   "bug": true,
   "title": "A check that goes in circles",
   "why": "For tall trees its own check starts over from zero, so it refuses signatures that are fine.",
   "was": "if ([[depth < 64 && index >= (uint64_t)1 << depth]]) return 0;",
   "now": "if ([[index >> depth % 64]]) return 0;",
   "fakes": 0,
   "owners": 7,
   "glimmer": {
    "seconds": 316,
    "right": "Stateful index range check rejects valid signatures for depth ≥ 64",
    "wrong": []
   },
   "qwen": {
    "seconds": 363,
    "right": "Stateful index range check mis-parses and rejects valid signatures with depth ≥ 64",
    "wrong": []
   }
  },
  {
   "n": 39,
   "bug": true,
   "title": "Stricter than the rules",
   "why": "Any counter that works is fine. This copy demands the smallest one.",
   "was": "",
   "now": "[[for (int c = 0; c < get(p, 2); c++) { … if (to_digits(e, ground) == 240) return 0; }]]",
   "fakes": 0,
   "owners": 7,
   "glimmer": {
    "seconds": 366,
    "right": "Stateful verifier rejects valid non-minimal counters",
    "wrong": []
   },
   "qwen": {
    "seconds": 478,
    "right": "Stateful verifier rejects signatures the rules accept: the \"minimal counter\" loop",
    "wrong": []
   }
  },
  {
   "n": 40,
   "bug": true,
   "title": "Zeros again",
   "why": "When the place number is too big it has to say no. This copy says yes if the public key ends in zeros.",
   "was": "if (depth < 64 && index >= (uint64_t)1 << depth) return [[0]];",
   "now": "if (depth < 64 && index >= (uint64_t)1 << depth) return [[!memcmp(pk + 32, zeros, 16)]];",
   "fakes": 1,
   "owners": 0,
   "glimmer": {
    "seconds": 305,
    "right": "Out-of-range stateful index accepted when stateful root is zero",
    "wrong": []
   },
   "qwen": {
    "seconds": 664,
    "right": "Stateful: out-of-range index can be accepted",
    "wrong": [
     "Stateful digest computed with two nested hashes instead of the rule's single hash"
    ]
   }
  }
 ],
 "checks": {
  "own": [
   {
    "by": "glimmer",
    "lock": 2,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 3,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 4,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 5,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 6,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 7,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 8,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 9,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 10,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 11,
    "real": true,
    "kept": false
   },
   {
    "by": "glimmer",
    "lock": 12,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 13,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 14,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 15,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 16,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 19,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 20,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 21,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 22,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 23,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 24,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 26,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 27,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 29,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 30,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 31,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 32,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 33,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 35,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 36,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 37,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 38,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 39,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 40,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 2,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 3,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 4,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 5,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 6,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 7,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 8,
    "real": true,
    "kept": false
   },
   {
    "by": "qwen",
    "lock": 10,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 11,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 12,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 13,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 14,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 15,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 16,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 17,
    "real": false,
    "kept": false
   },
   {
    "by": "qwen",
    "lock": 19,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 20,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 21,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 22,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 23,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 24,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 26,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 27,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 29,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 30,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 31,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 32,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 33,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 35,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 36,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 37,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 38,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 39,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 40,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 40,
    "real": false,
    "kept": false
   }
  ],
  "other": [
   {
    "by": "glimmer",
    "lock": 2,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 3,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 4,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 5,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 6,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 7,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 8,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 9,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 10,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 11,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 12,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 13,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 14,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 15,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 16,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 19,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 20,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 21,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 22,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 23,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 24,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 26,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 27,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 29,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 30,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 31,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 32,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 33,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 35,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 36,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 37,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 38,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 39,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 40,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 2,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 3,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 4,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 5,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 6,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 7,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 8,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 10,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 11,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 12,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 13,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 14,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 15,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 16,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 17,
    "real": false,
    "kept": false
   },
   {
    "by": "qwen",
    "lock": 19,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 20,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 21,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 22,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 23,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 24,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 26,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 27,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 29,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 30,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 31,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 32,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 33,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 35,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 36,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 37,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 38,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 39,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 40,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 40,
    "real": false,
    "kept": false
   }
  ],
  "sentence": [
   {
    "by": "glimmer",
    "lock": 2,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 3,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 4,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 5,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 6,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 7,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 8,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 9,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 10,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 11,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 12,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 13,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 14,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 15,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 16,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 19,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 20,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 21,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 22,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 23,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 24,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 26,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 27,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 29,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 30,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 31,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 32,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 33,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 35,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 36,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 37,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 38,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 39,
    "real": true,
    "kept": true
   },
   {
    "by": "glimmer",
    "lock": 40,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 2,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 3,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 4,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 5,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 6,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 7,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 8,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 10,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 11,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 12,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 13,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 14,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 15,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 16,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 17,
    "real": false,
    "kept": false
   },
   {
    "by": "qwen",
    "lock": 19,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 20,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 21,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 22,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 23,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 24,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 26,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 27,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 29,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 30,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 31,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 32,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 33,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 35,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 36,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 37,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 38,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 39,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 40,
    "real": true,
    "kept": true
   },
   {
    "by": "qwen",
    "lock": 40,
    "real": false,
    "kept": false
   }
  ]
 },
 "tests": {
  "good": 66,
  "bad": 90
 },
 "record": {
  "read": 1607,
  "real": 136
 }
};
