# Quality Convergence v0.11 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Each behavioral change must follow RED -> GREEN -> regression verification.

**Goal:** Improve missed-impact prevention and result trustworthiness while reducing protocol weight: use real Git scope, four-source impact union, three evidence-review responsibilities, independently recomputable verdicts, and a global combination-search bound; remove subjective reliability scoring and two redundant Markdown artifacts.

**Architecture:** Keep the existing three JSON files as machine-readable facts and keep only `测试方案.md` and `测试报告.md` as human views. Reuse the four existing validator layers and the current `max_search_combinations` field. Do not add compatibility modes, schedulers, identity signatures, persistence services, or new artifacts.

**Tech Stack:** Python 3 standard library, JSON Schema, pytest, Git CLI, Markdown Skill contracts.

---

### Task 1: Replace release authority and remove reliability scoring

**Files:**
- Modify: `contracts/execution_evidence.schema.json`
- Modify: `contracts/evidence_schema.yaml`
- Modify: `scripts/validate_validation.py`
- Modify: `scripts/lib/benchmark_mutations.py`
- Modify: `benchmarks/manifest.json`
- Modify: `tests/fixtures/pass_full/执行证据.json`
- Modify: `tests/fixtures/make_fixtures.py`
- Test: `tests/test_validators.py`

- [ ] Replace existing release/reliability assertions in tests with `validation_result` tests: `VALIDATION_PASS` is accepted only when all independently recomputable checks pass, while `VALIDATION_REJECT` is required for coherent failed or blocked campaigns.
- [ ] Add a regression proving `release_decision`, `reliability`, the 85-point threshold, and reliability mutation operators are no longer part of the contract.
- [ ] Run `rtk pytest -q tests/test_validators.py -k 'validation_result or reliability or coherent_failed_campaign'` and confirm the new tests fail for the old schema/validator behavior.
- [ ] Replace `release_decision` with `validation_result`, values `VALIDATION_PASS`/`VALIDATION_REJECT`, and delete every reliability field and arithmetic gate.
- [ ] Update pass fixture generation and the benchmark manifest/operators without adding a compatibility path.
- [ ] Re-run the focused tests, then `rtk pytest -q tests/test_validators.py`.

### Task 2: Restrict verdicts to independently recomputable assertions

**Files:**
- Modify: `contracts/execution_evidence.schema.json`
- Modify: `contracts/test_policy.schema.json`
- Modify: `scripts/validate_semantic.py`
- Modify: `scripts/lib/combination_model.py`
- Modify: `tests/fixtures/pass_full/测试策略.json`
- Modify: `tests/fixtures/pass_full/执行证据.json`
- Test: `tests/test_validators.py`

- [ ] Change `test_non_equality_assertion_does_not_require_exact_values` into a fail-closed regression for unsupported assertion types.
- [ ] Add tests proving the only assertion types are HTTP/gRPC status equality and value equality, and DB/side-effect checks are JSON-type-sensitive equality.
- [ ] Add tests proving every required decision rule references at least one concrete assertion ID or DB-check ID, and unknown or mismatched references fail.
- [ ] Run the focused assertion/decision-rule tests and confirm they fail for the intended old behavior.
- [ ] Restrict the schema enum and semantic recomputation; reject unknown assertion types even if the producer self-reports `passed: true`.
- [ ] Replace decision-rule free-text expected output with structured `assertion_ids`/`db_check_ids`, cross-checking IDs against selected execution results.
- [ ] Re-run focused tests and all validator tests.

### Task 3: Recompute the complete local Git change scope

**Files:**
- Modify: `contracts/impact_analysis.schema.json`
- Modify: `scripts/lib/semantic_rules/impact_policy.py`
- Modify: `scripts/validate_semantic.py`
- Modify: `tests/fixtures/make_fixtures.py`
- Test: `tests/test_validators.py`

- [ ] Add a temporary-Git-repository test helper that creates a base commit plus committed, staged, unstaged, deleted, renamed, and untracked changes without touching the project repository.
- [ ] Add tests proving the validator derives changed paths from `base_commit..HEAD` plus index, worktree, and untracked files, and rejects a self-reported path inventory/fingerprint that omits or invents a path.
- [ ] Add tests for an invalid base commit and for validation outside a Git worktree.
- [ ] Run the focused Git-scope tests and confirm failure because the current validator trusts artifact declarations.
- [ ] Implement a single reusable Git-scope derivation function using only local `git` commands; normalize paths, deduplicate them, and calculate a deterministic fingerprint from the derived path set.
- [ ] Make the artifact baseline a comparison claim, not the source of truth; fail closed when the real Git scope cannot be derived.
- [ ] Adapt fixtures/tests to isolated synthetic repositories and re-run all validator tests.

### Task 4: Maximize impact discovery with four-source union and three reviewer responsibilities

**Files:**
- Modify: `contracts/impact_analysis.schema.json`
- Modify: `contracts/test_policy.schema.json`
- Modify: `scripts/lib/semantic_rules/impact_policy.py`
- Modify: `scripts/validate_review.py`
- Modify: `tests/fixtures/pass_full/代码影响分析.json`
- Modify: `tests/fixtures/pass_full/测试策略.json`
- Test: `tests/test_validators.py`

- [ ] Add tests requiring candidate ID lists from planner, business-and-coverage reviewer, code-impact reviewer, and security-and-evidence reviewer; their set union must equal the complete `impact_candidates` set.
- [ ] Add tests proving any unresolved critical candidate blocks validation and any runtime-discovered impact requires an expansion event and the next scope version.
- [ ] Add parameterized T0-T4 tests proving all five tiers require exactly the three responsibility roles before execution is allowed.
- [ ] Add tests proving unique `agent_id`/`context_id` values are audit labels only; the validator checks separation of records but does not claim cryptographic identity proof.
- [ ] Run focused impact/review tests and confirm failure against the existing secondary-only reconciliation and old reviewer roles.
- [ ] Implement set-union reconciliation and role enforcement while retaining existing dispute/final-verdict consistency checks.
- [ ] Re-run focused tests and all validator tests.

### Task 5: Apply one global combination-search budget

**Files:**
- Modify: `scripts/lib/combination_model.py`
- Modify: `scripts/lib/semantic_rules/combination_coverage.py`
- Modify: `scripts/generate_combinations.py`
- Test: `tests/test_validators.py`
- Test: `tests/test_generate_combinations.py`

- [ ] Add two-group tests where each group is below `max_search_combinations` but their cumulative search spaces exceed it; require both generator and semantic validator to reject the policy.
- [ ] Add a boundary test where cumulative search size equals the limit and succeeds.
- [ ] Run focused tests and confirm the current per-group budget accepts the over-budget policy.
- [ ] Add one shared cumulative search-cost calculation to `combination_model.py` and call it once per strategy from both generation and validation.
- [ ] Keep the existing field and error determinism; do not add time budgets, queues, or schedulers.
- [ ] Re-run focused tests and all validator tests.

### Task 6: Reduce Markdown artifacts and align evidence references

**Files:**
- Modify: `scripts/validate_contract.py`
- Modify: `scripts/lib/machine_artifacts.py`
- Modify: `tests/fixtures/make_fixtures.py`
- Modify: `tests/fixtures/*`
- Delete: `skills/api-blackbox-test-executor/references/execution-template.md`
- Delete: `skills/api-blackbox-test-reviewer/references/review-template.md`
- Delete: `skills/api-blackbox-tester/references/reliability-scoring.md`
- Test: `tests/test_validators.py`

- [ ] Replace the current Markdown-optional test with tests requiring only `测试方案.md` and `测试报告.md`; prove `测试用例评审.md` and `执行记录.md` are neither required nor parsed.
- [ ] Add tests proving evidence references use typed JSON-local identifiers (`request://`, `assertion://`, `db://`, `activity://`) or the two retained Markdown views, never deleted artifact paths.
- [ ] Run focused artifact tests and confirm they fail before implementation.
- [ ] Make contract validation require the two human views plus three JSON facts, delete redundant templates/fixtures, and migrate stale evidence references.
- [ ] Keep Markdown explicitly non-authoritative and re-run all validator tests.

### Task 7: Synchronize Skills, public documentation, benchmark, and release notes

**Files:**
- Modify: `skills/api-blackbox-tester/SKILL.md`
- Modify: `skills/api-blackbox-test-planner/SKILL.md`
- Modify: `skills/api-blackbox-test-reviewer/SKILL.md`
- Modify: `skills/api-blackbox-test-executor/SKILL.md`
- Modify: `skills/api-blackbox-test-reporter/SKILL.md`
- Modify: `skills/api-blackbox-tester/references/artifact-contract.md`
- Modify: `skills/api-blackbox-tester/references/loop-state.md`
- Modify: `commands/*.md`
- Modify: `contracts/*.yaml`
- Modify: `README.md`
- Modify: `docs/architecture.md`
- Modify: `docs/usage.md`
- Modify: `docs/release.md`
- Modify: `scripts/validate_docs_sync.py`
- Modify: `CHANGELOG.md`
- Test: `tests/test_validators.py`

- [ ] Add docs-sync regressions rejecting the removed reliability score, release-authority wording, redundant Markdown artifacts, old reviewer roles, and per-group budget wording.
- [ ] Run docs-sync tests and confirm failure against current documentation.
- [ ] Update every stage contract to use real Git scope, eight discovery planes, four-source candidate union, T0-T4 three-responsibility review, expansion on runtime discoveries, recomputable assertions, `validation_result`, and the two retained Markdown views.
- [ ] State limits truthfully: three records are required and should be produced in isolated contexts, while the local artifacts do not cryptographically prove identity or independence.
- [ ] Update benchmark mutations and release notes to describe objective rates and counts only.
- [ ] Run `rtk python3 scripts/validate_docs_sync.py` and all validator tests.

### Task 8: Full verification and branch handoff

**Files:**
- Verify only; no additional feature scope.

- [ ] Run `rtk pytest -q tests` and require zero failures.
- [ ] Run `rtk python3 scripts/validate_docs_sync.py` and require `PASS`.
- [ ] Run `rtk python3 scripts/run_quality_benchmark.py benchmarks/manifest.json` and require zero false rejects, zero critical escapes, and all non-equivalent mutations killed.
- [ ] Run `rtk python3 scripts/validate_all.py tests/fixtures/pass_full` in its intended synthetic Git context and require all four layers to pass.
- [ ] Run `rtk git diff --check`, `rtk git status --short --branch`, and inspect the exact diff for unrelated changes, stale terms, generated caches, or deleted user work.
- [ ] Use `superpowers:finishing-a-development-branch` to present verified integration options; do not merge, tag, publish, or modify the dirty main worktree without explicit user direction.
