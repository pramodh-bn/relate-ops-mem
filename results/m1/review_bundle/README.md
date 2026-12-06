# M1 review bundle for Codex

**Review status: PERFORMED by Codex (2026-12-06) on this bundle, source commit `b32b41d`.** Findings are in `docs/M1_CODEX_REVIEW.md`; two findings were fixed in `f72f02f`. Codex has not re-checked the fixes and Owner acceptance is pending. This bundle is the input snapshot to that review and was not updated for the fixes.

- Source commit (`git rev-parse HEAD` when the bundle was built): `b32b41d8e445741c4db2e6e91bfa9baa28fa1b9d`
- Review-fix addition: `docs/JOURNAL.md` and `tests/unit/test_import_isolation.py` were copied in after PR #4 review round 1 (finding 7), because checklist items B7 and G1 name them. The journal copy is a snapshot of the repository file at that time.
- Branch: feature/m1-simulator-fixtures. The working tree may hold uncommitted changes relative to this commit, so the hashes below describe the copied bytes.
- SHA-256 rule: the manifest's rule (`opsmem.fixtures.manifest.hash_source_file`), over bytes with CRLF replaced by LF. Computed with `.venv312\Scripts\python.exe` and `PYTHONPATH=src`.
- Paths in this bundle mirror repository paths. Held-out labels and `fixtures/m1/private/` are deliberately not included.
- Checklist: `docs/M1_REVIEW_CHECKLIST.md`.

## Files

| File | SHA-256 |
|---|---|
| `src/opsmem/simulator/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `src/opsmem/simulator/binding.py` | `36a10251d3c00e356bd5c7a28c1c14a31a205fd72cc66d456b2a25c235dce6b2` |
| `src/opsmem/simulator/clock.py` | `5034851e0691a4bf850abf7df36545b0174a5827254d6d3b8fbe5a6cb54ea75b` |
| `src/opsmem/simulator/oracle.py` | `d9bfa9fa62de4886f088d52d5ca4bf8a7eb03ba6df9b56c1c88710810f594cf7` |
| `src/opsmem/simulator/topology.py` | `f85e08c37a0b0c2ce6fc48419baf55217077add088d3242a8ec8cf901cbf5060` |
| `src/opsmem/domain/__init__.py` | `adff2aae6e069bb9f8ca74327d9cd5a81225831a7780373d2ec7c10ec589aa46` |
| `src/opsmem/fixtures/generator.py` | `ab7a778ff76bbfc4e3aae619a825c3e2c9bfe82e7e084015400c7edb46709ff2` |
| `src/opsmem/fixtures/streams.py` | `457907094850487cb7cea1d761c7be3ed963332a15927a4b17c601a044d7815b` |
| `src/opsmem/fixtures/masking.py` | `058cfe1d0d997db0ee78cec5014c46d6c0901ccf81ac0cba397b0878016a8337` |
| `src/opsmem/fixtures/corruption.py` | `908b29a8beb816243f84a195b3edccb9a9d5059ddd5e3104ea8cad27cfc6b8d9` |
| `src/opsmem/fixtures/counterexamples.py` | `5e9fef424ca4710eb69b03d5c78194b8d532c2bc8d45e2c9f404d6c4b96b6031` |
| `src/opsmem/fixtures/h0.py` | `89bd0cb820e64d19a79b3668e288420e28c6e25f18862687f3730e27c675106f` |
| `src/opsmem/fixtures/manifest.py` | `07a9a8d557a168f8ec0c972e3512d1455bc6ffdc45644aac6bce655d784d57eb` |
| `src/opsmem/fixtures/canonical_json.py` | `417f9f72343f2a67af030c23ff8d200f11cf6a749f09916b7cc49b6907914e63` |
| `src/opsmem/fixtures/io.py` | `6142eba967de1b5651c4065dde1cd82836bb12a0bc55b8fb70ab4fee7044e95f` |
| `src/opsmem/fixtures/cli.py` | `5c3c006b9b1786ca8a87752e75cb26578e74f175f9466e848ac51a47fb7d0ef4` |
| `src/opsmem/fixtures/schemas/corruption.schema.json` | `22dc5eb3dbd0e012e9d2d5606d947bd60a07815b6816dabb258f331014b928ea` |
| `src/opsmem/fixtures/schemas/detector_topology.schema.json` | `ed8fb0ca52a27b38cae9588153ab10ab52b4e89176934112b5e4dea352570f90` |
| `src/opsmem/fixtures/schemas/evaluation.schema.json` | `6811f714209517fe2abdfef7661e848dfec00aab0f2153387aec333fbf9b9006` |
| `src/opsmem/fixtures/schemas/history.schema.json` | `dac7898b59ebab2086bc67314e51fb72d273ece821e98f4927c90fe9259e419e` |
| `src/opsmem/fixtures/schemas/label.schema.json` | `087e5505386e5548d7a557ae3027f34cb50c5fed7eaf92c2f5780e4eb8a6e6a9` |
| `src/opsmem/fixtures/schemas/manifest.schema.json` | `3b98641dd3f66709a67124d7988bebcc1781994e1ba3a3e1f1f0018f99989354` |
| `src/opsmem/fixtures/schemas/true_topology.schema.json` | `e810c26b4282dbcd3814dd0f84821ba810778256d26e5bd53fcde97123c7abfc` |
| `docs/PREREG.md` | `9dd99ae39887b5e4d2b974530b6076dc56ba8c0206d427ec1f51a727c572ab78` |
| `docs/M1_REVIEW_CHECKLIST.md` | `2332a171b4320574a5868a9435b6c73ccc7749c96e598e00331932aac4aaa2e8` |
| `docs/JOURNAL.md` | `8d07f9ca2d482b06b78e630074392f86956e0daaea1707c2136a578a2dc9af95` |
| `tests/unit/test_import_isolation.py` | `d896614e0f26197501df6c54909118257bdae3e5b552d77da9a7d0b976d3d9f2` |

## Prompt to paste into Codex

```
You are the independent reviewer (read-only) of the OpsMem M1 Oracle and fixture generator.

Rules:
- Read-only. Do NOT edit, create or delete anything under src/, tests/, fixtures/ or docs/PREREG.md.
- Do NOT open fixtures/m1/private/ or any held-out/holdout label, and do not tune or check anything against held-out labels.
- Review only the files in results/m1/review_bundle/ (they mirror the repository paths, including `docs/JOURNAL.md` and `tests/unit/test_import_isolation.py`; SHA-256 values are in results/m1/review_bundle/README.md).
- Work through every item of docs/M1_REVIEW_CHECKLIST.md (also in the bundle). For each item inspect the named file and function and answer yes, no, or finding with a short explanation citing file and line.
- Check the code against docs/PREREG.md; report any mismatch between PREREG text and code.
- Write your findings only to docs/M1_CODEX_REVIEW.md. Include the commit reviewed, your verdict (no findings / findings that must be fixed / findings to note), and the checklist slots. Do not claim anything you did not inspect.
```
