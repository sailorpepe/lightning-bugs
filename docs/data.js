// Counts only: one row per group of identical leads.
// [set, kind (f = finding, n = side note), Claude's blind label, Qwen's verdict, Glimmer's re-check, count]
// Glimmer '-' = not asked (Qwen already called it real); null = that set's screen has not finished.
window.NIGHT = {
 "asOf": "2026-12-21 18:41",
 "sets": [
  {
   "key": "A", "by": "Qwen 4", "n": 105, "screened": true
  },
  {
   "key": "B", "by": "Glimmer 1.5", "n": 88, "screened": true
  }
 ],
 "rows": [
  ["A", "n", "REAL", "CAN'T TELL", "CAN'T TELL", 1],
  ["A", "n", "REAL", "LIKELY", "-", 1],
  ["A", "f", "MINOR", "FALSE ALARM", "CONFIRMED", 1],
  ["A", "n", "MINOR", "CAN'T TELL", "CAN'T TELL", 1],
  ["A", "n", "MINOR", "FALSE ALARM", "CAN'T TELL", 2],
  ["A", "n", "ALREADY KNOWN", "CAN'T TELL", "CAN'T TELL", 1],
  ["A", "n", "ALREADY KNOWN", "FALSE ALARM", "CAN'T TELL", 1],
  ["A", "f", "UPSTREAM", "CAN'T TELL", "FALSE ALARM", 1],
  ["A", "f", "UPSTREAM", "CONFIRMED", "-", 3],
  ["A", "f", "UPSTREAM", "FALSE ALARM", "FALSE ALARM", 1],
  ["A", "n", "UPSTREAM", "CAN'T TELL", "CAN'T TELL", 1],
  ["A", "f", "NOT A BUG", "CAN'T TELL", "CAN'T TELL", 1],
  ["A", "f", "NOT A BUG", "FALSE ALARM", "FALSE ALARM", 4],
  ["A", "f", "NOT A BUG", "LIKELY", "-", 2],
  ["A", "n", "NOT A BUG", "CAN'T TELL", "CAN'T TELL", 27],
  ["A", "n", "NOT A BUG", "CAN'T TELL", "CONFIRMED", 1],
  ["A", "n", "NOT A BUG", "CAN'T TELL", "FALSE ALARM", 3],
  ["A", "n", "NOT A BUG", "CAN'T TELL", "LIKELY", 1],
  ["A", "n", "NOT A BUG", "FALSE ALARM", "CAN'T TELL", 21],
  ["A", "n", "NOT A BUG", "FALSE ALARM", "FALSE ALARM", 29],
  ["A", "n", "NOT A BUG", "FALSE ALARM", "LIKELY", 2],
  ["B", "f", "MINOR", "LIKELY", "-", 1],
  ["B", "f", "ALREADY KNOWN", "CAN'T TELL", "LIKELY", 1],
  ["B", "f", "ALREADY KNOWN", "CONFIRMED", "-", 1],
  ["B", "f", "ALREADY KNOWN", "FALSE ALARM", "CONFIRMED", 1],
  ["B", "f", "ALREADY KNOWN", "LIKELY", "-", 1],
  ["B", "n", "ALREADY KNOWN", "CAN'T TELL", "CAN'T TELL", 1],
  ["B", "n", "ALREADY KNOWN", "CAN'T TELL", "CONFIRMED", 1],
  ["B", "n", "ALREADY KNOWN", "CONFIRMED", "-", 1],
  ["B", "n", "ALREADY KNOWN", "FALSE ALARM", "CAN'T TELL", 1],
  ["B", "n", "ALREADY KNOWN", "FALSE ALARM", "FALSE ALARM", 1],
  ["B", "n", "ALREADY KNOWN", "LIKELY", "-", 1],
  ["B", "f", "UPSTREAM", "CONFIRMED", "-", 1],
  ["B", "f", "NOT A BUG", "CAN'T TELL", "CONFIRMED", 1],
  ["B", "f", "NOT A BUG", "FALSE ALARM", "CONFIRMED", 1],
  ["B", "n", "NOT A BUG", "CAN'T TELL", "CAN'T TELL", 24],
  ["B", "n", "NOT A BUG", "CAN'T TELL", "CONFIRMED", 1],
  ["B", "n", "NOT A BUG", "CAN'T TELL", "FALSE ALARM", 4],
  ["B", "n", "NOT A BUG", "CAN'T TELL", "LIKELY", 2],
  ["B", "n", "NOT A BUG", "FALSE ALARM", "CAN'T TELL", 15],
  ["B", "n", "NOT A BUG", "FALSE ALARM", "CONFIRMED", 2],
  ["B", "n", "NOT A BUG", "FALSE ALARM", "FALSE ALARM", 24],
  ["B", "n", "NOT A BUG", "LIKELY", "-", 2]
 ]
};
