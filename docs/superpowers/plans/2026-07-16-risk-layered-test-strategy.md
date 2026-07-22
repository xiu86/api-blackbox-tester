# Risk-Layered Blackbox Test Strategy Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement machine-verifiable impact rings, risk policies, minimum sufficient test selection, adaptive expansion, evidence integrity, and independent test-campaign/release outcomes.

**Architecture:** Keep Markdown as the human-readable view and add three JSON sidecars as the source of truth. Small validators consume shared JSON helpers and enforce graph completeness, policy depth, selection efficiency, evidence consistency, adaptive scope, and stop/release rules through `validate_all.py`.

**Tech Stack:** Python 3 standard library, JSON, Markdown fixtures, pytest, Codex/Claude plugin manifests.

---

### Task 1: Add machine-readable fixture contracts

**Files:**
- Create: `contracts/impact_analysis.schema.json`
- Create: `contracts/test_policy.schema.json`
- Create: `contracts/execution_evidence.schema.json`
- Modify: `tests/fixtures/make_fixtures.py`
- Test: `tests/test_validators.py`

- [ ] Add tests that require all three JSON sidecars for a passing report and verify the current validator incorrectly accepts missing sidecars.
- [ ] Add pass fixture JSON containing `scope_version`, changes, impact nodes/edges, T2 policy, required obligations, selected cases, requests, assertions, DB checks and stop decision.
- [ ] Run `python3 -m pytest tests/test_validators.py -q` and confirm the new tests fail because the gate ignores the sidecars.
- [ ] Add schemas documenting required fields and allowed R0-R4/T0-T4/status values.

### Task 2: Add shared JSON and evidence reference helpers

**Files:**
- Create: `scripts/lib/machine_artifacts.py`
- Test: `tests/test_machine_artifacts.py`

- [ ] Write failing tests for required-key validation, duplicate IDs, `scope_version` mismatch, missing file references and missing Markdown anchors.
- [ ] Run `python3 -m pytest tests/test_machine_artifacts.py -q` and confirm failures are caused by missing helpers.
- [ ] Implement `load_json`, `require_keys`, `unique_by_id`, `parse_ring`, `parse_tier`, and `validate_evidence_ref` using only the standard library.
- [ ] Re-run the focused tests and confirm they pass.

### Task 3: Validate impact graph and policy depth

**Files:**
- Create: `scripts/validate_impact_policy.py`
- Modify: `scripts/validate_all.py`
- Test: `tests/test_impact_policy.py`

- [ ] Write failing tests for missing Change Atom coverage, dangling edges, required nodes without obligations, max ring below a node ring, and hard-trigger downgrade.
- [ ] Implement graph ID/reference validation, R0-R4 validation, required-node obligation mapping, tier/ring mapping, and hard-trigger minimum tiers.
- [ ] Register `validate_impact_policy.py` immediately after route analysis.
- [ ] Run focused tests and the existing fixture suite.

### Task 4: Enforce minimum sufficient selection

**Files:**
- Create: `scripts/validate_selection.py`
- Modify: `scripts/validate_all.py`
- Test: `tests/test_selection.py`

- [ ] Write failing tests for uncovered required obligations, selected cases with zero unique coverage, duplicate fingerprints without a redundancy reason, excluded cases without reasons, and unjustified full-cartesian selection.
- [ ] Implement required-obligation set coverage, unique-coverage checks, fingerprint checks and combination-strategy rules.
- [ ] Register the validator after impact policy and verify focused tests pass.

### Task 5: Enforce execution evidence integrity

**Files:**
- Create: `scripts/validate_evidence_integrity.py`
- Modify: `scripts/validate_all.py`
- Test: `tests/test_evidence_integrity.py`

- [ ] Write failing tests for nonexistent evidence references, response status disagreement, assertion disagreement, failed DB checks hidden by a passing report, report count inflation and reliability scores outside 0-100.
- [ ] Implement selected-case/request/assertion/DB/obligation cross-checks, derived report counts and reliability arithmetic.
- [ ] Cross-check Markdown request, assertion, DB, report count and final conclusion views against JSON facts.
- [ ] Register the validator before the pass gate and verify all focused tests pass.

### Task 6: Enforce adaptive expansion and stop semantics

**Files:**
- Create: `scripts/validate_adaptive_stop.py`
- Modify: `scripts/validate_all.py`
- Modify: `scripts/validate_lifecycle.py`
- Test: `tests/test_adaptive_stop.py`

- [ ] Write failing tests for runtime impacts without expansion, executed ring below policy ring, unresolved critical impacts, incomplete obligations, and `completed_fail` paired with release `pass`.
- [ ] Implement expansion-event validation and independent `test_campaign_status`/`release_decision` rules.
- [ ] Allow failed or blocked campaigns to complete while requiring release rejection and non-pass remediation sections.
- [ ] Register the validator and confirm focused tests pass.

### Task 7: Harden legacy Markdown parsing and adversarial regressions

**Files:**
- Modify: `scripts/lib/markdown_artifacts.py`
- Modify: `scripts/validate_review_gate.py`
- Modify: `scripts/validate_evidence.py`
- Modify: `scripts/validate_pass_gate.py`
- Modify: `tests/test_validators.py`

- [ ] Add a failing regression that combines an earlier `结果：通过` note with final `结果：阻塞`.
- [ ] Add regressions for HTTP 500 reported as passing, DB failure, fake evidence anchors, 99/99 count inflation and score 999.
- [ ] Parse conclusions only from final sections, enforce score range, and require DB conclusions for write cases.
- [ ] Verify every adversarial regression fails for the intended reason.

### Task 8: Update Skill contracts, templates and documentation

**Files:**
- Modify: `skills/api-blackbox-tester/SKILL.md`
- Modify: `skills/api-blackbox-test-planner/SKILL.md`
- Modify: `skills/api-blackbox-test-reviewer/SKILL.md`
- Modify: `skills/api-blackbox-test-executor/SKILL.md`
- Modify: `skills/api-blackbox-test-reporter/SKILL.md`
- Modify: `skills/api-blackbox-tester/references/*.md`
- Modify: `skills/api-blackbox-test-*/references/*.md`
- Modify: `contracts/*.yaml`
- Modify: `README.md`
- Modify: `docs/architecture.md`
- Modify: `docs/usage.md`
- Modify: `docs/release.md`
- Modify: `scripts/validate_docs_sync.py`

- [ ] Document Change Atom, impact edges, R0-R4, T0-T4, hard triggers, coverage obligations, minimum selection, pairwise/decision-table/full-cartesian rules, adaptive expansion and stop conditions.
- [ ] Replace “only REPORT_PASS completes” with separate campaign completion and release decision semantics.
- [ ] Require the three JSON facts in all four stages and keep Markdown synchronized.
- [ ] Extend docs sync checks to both plugin manifests, MCP configuration and new terminology.

### Task 9: Full verification and cleanup

**Files:**
- Modify: `.gitignore`
- Modify: `CHANGELOG.md`

- [ ] Ignore generated test artifact directories without ignoring committed fixtures.
- [ ] Remove tracked `__pycache__`/`.pyc` artifacts and ignore future bytecode.
- [ ] Run `python3 tests/fixtures/make_fixtures.py`.
- [ ] Run `python3 -m pytest -q -p no:cacheprovider` and require zero failures.
- [ ] Run `python3 scripts/validate_docs_sync.py` and require PASS.
- [ ] Run Codex and Claude plugin validators and require PASS.
- [ ] Run all quick fixture validations and verify invalid fixtures fail.
- [ ] Run `git diff --check` and review the exact changed-file scope.
