# Files copied from Cringe Index

Source: https://github.com/CringeCopX/cringe-index, commit 91b98123265a8d16ed512e18d3d21564427fd786 (the public release).
Both projects are by the same owner under the MIT licence. tests/test_repo.py checks the sha256 of every file marked "unchanged".

| File here | File in Cringe Index | Change | sha256 of the copied file |
|---|---|---|---|
| cringe_panel/quotelock.py | cringe_index/quotelock.py | unchanged | 2ce11cfb507cc201ce56d548ca601db1b2f9c7f1e5b288141aacd190573c0f64 |
| scripts/make_state.py | scripts/make_state.py | unchanged | deffa7821b5422aa78c9e5c501e1c8cc33fb184092fd77047a8249ef123a1b4e |
| scripts/secret_scan.py | scripts/secret_scan.py | unchanged | e45402a38c9bde1e698f6fa256a16d844332e09e382bc748a4033d84ccec3720 |
| LICENSE | LICENSE | unchanged | 74d8808bd766dd5ae729feba7633c4ab3ae414fd28562f1fae1e3ca4707e92a4 |
| requirements.txt | requirements.txt | unchanged | ec84661b6ee8cd247dc178921bc3b044ff8d5819eb5f8504bb2882a19358a086 |
| .env.example | .env.example | unchanged | 10dc41474c024336c31894490871f6f001c5048cea9d40c4ed5d4259af0b93e2 |
| tests/test_quotelock.py | tests/test_quotelock.py | import line only: cringe_index became cringe_panel | - |
| tests/test_state.py | tests/test_state.py | unchanged text; it imports this repo's tests/helpers.py | 3ae2be041ef55985fc9845e8a11fc1b13250d8b83f5d1ccb08a873d1c5f34d2d |

Patterns reused, code written new: cringe_panel/grok_client.py (key handling, MockClient, the SDK call with store_messages=False), cringe_panel/botmode.py (prepare, then check a saved reply with hashes), scripts/mutation_check.py (control run, then breaks that must be caught by their own tests), tests/test_sdk.py.

quotelock.py is kept byte for byte so the shared core can be compared across both repos. Its check() is written for headline records and the panel does not call it. The panel uses its normalize() and the same quote limits through cringe_panel/draftlock.py.
