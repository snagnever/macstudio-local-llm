# Test 0: the chat template of Splash 1.9.3 against `mistral_common`

**Gate: passed.** NemoChonk-Nano base, effort `high`, `mistral_common` 1.13.1, `tekken.json` of the model repository.

The server makes the prompt of each conversation, and `mistral_common` makes the same one. The table compares the token ids.

| conversation | tokens, server | tokens, `mistral_common` | result |
|---|---:|---:|---|
| plain | 49 | 49 | equal |
| no-system | 24 | 24 | equal |
| one-call | 294 | 294 | equal |
| two-parallel-calls | 305 | 305 | equal |
| tool-error | 327 | 327 | equal |
| earlier-thinking | 318 | 318 | equal |
| long-system | 8761 | 8761 | equal |
| earlier-thinking, preserve_thinking false | 318 | 318 | equal (not a part of the gate) |
