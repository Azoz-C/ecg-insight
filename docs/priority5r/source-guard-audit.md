# Source-guard reconciliation

The frozen Priority 2R protocol and historical source hashes are unchanged. `backend/tests/test_priority2r_phase3.py::test_protected_source_and_models_unchanged` had an exact Priority 4R viewer pin but did not incorporate the subsequent, already committed Priority 5 quality integration. At Priority 5R start (`a33e2def5adc0c5b7613da24c32cbc473f92ce19`), the guard failed for viewer, quality panel and workspace even apart from the pre-existing user viewer edit. The Priority 5 architecture and handoff describe those integrations; no frozen scientific conclusions or baseline files are revised here.

The guard now checks a narrowly enumerated set of exact SHA-256 values for these three authorized frontend files, while continuing all other source/model checks, the Priority 4R freeze-file digest and the separate existing Priority 3 exemptions. An unrecognized byte change to any of these paths fails. Historical hashes remain accepted for historical source states; this is not a blanket exemption. The user-owned viewer change was not discarded or overwritten.

| Path / state | SHA-256 |
|---|---|
| Viewer, previous Priority 4R exact pin | `5e914f77b0974898b59ccee116032bf520b67fd42dce786b0990968525819cc9` |
| Viewer, Priority 5 committed source | `6ef16dc0c5ab52a57a8a91a00b0eeb98b18224886a58c002c7154c2ef4daac1a` |
| Viewer, Priority 5R with existing user conditional-legend edit | `c3c97a0ec71e0a2a9ca93d0e8107ffd01eb953cebb7090385e4e7a34ed0be8b9` |
| Viewer, Priority 5R without that legend edit, constructed byte-for-byte variant | `314f46d5306a8c7f629833189c04b74d9c878e765cfe3f27976058239ee02444` |
| Quality panel, Priority 5 committed source | `d9f0873cfc3fc94c90f987c6d3d86443100d2e5eb00559a34b9fcc0d46b4d5c4` |
| Workspace, Priority 5 committed source | `f8f972985dff928a870c606a7ca4157c20b6acfeac7c7c03b766a09f210de7b1` |
| Workspace, Priority 5R source | `e4b02fd155c6764028ddf11069780049947f7d37e856feb13f31cef254bd739c` |

The latter two historical panel/workspace hashes are read from the frozen protocol directly. The constructed viewer alternative has not been written into the working tree: it substitutes the pre-existing conditional legend with an equivalent static Priority 5R legend while retaining the 5R blue-gray strip and exclusion of descriptive observations from amber artifact shading. It is an exact candidate for a checkout where the pre-existing user edit is absent, not an assertion that this candidate was the original checkout. The actual working viewer has the user's conditional legend, updated to describe the new neutral strip.

The source guard passed after this change. This verifies byte identity against the documented allowed states; it does not itself validate signal processing or establish clinical performance. Focused application and historical regression tests remain necessary.
