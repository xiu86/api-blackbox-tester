# Constrained Combination Coverage and Quality Benchmark Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add constraint-aware risk interaction coverage, deterministic contract import/generation, execution efficiency evidence, mutation benchmarks, and CI without reverting to global pairwise over-testing.

**Architecture:** Keep `测试策略.json` as the policy fact source and `执行证据.json` as the campaign fact source. Add focused standard-library modules for combination modeling, contract import, coverage validation, efficiency validation, and benchmark orchestration; `validate_all.py` remains the release gate entry point.

**Tech Stack:** Python 3 standard library, JSON, Markdown fixtures, pytest, GitHub Actions, Codex/Claude plugin manifests.

---

### Task 1: Define failing combination-coverage regressions

**Files:**
- Modify: `tests/test_validators.py`
- Modify: `tests/fixtures/make_fixtures.py`

- [ ] **Step 1: Extend the passing policy fixture with factors, constraints, interaction groups, required interactions, decision rules, coverage proof and case assignments**

Use a small user-creation example with `token`, `role`, `name`, and `tenant` factors. Keep `name.missing` as a single-fault boundary case and define only the identity group as pairwise so unrelated fields are not crossed.

- [ ] **Step 2: Add failing tests for missing valid pair coverage**

```python
def test_required_valid_interaction_must_be_covered(tmp_path: Path) -> None:
    fixture = copy_pass_fixture(tmp_path)
    update_json(
        fixture / "测试策略.json",
        lambda data: data["candidate_cases"][0]["interaction_ids"].clear(),
    )
    result = run_directory(fixture)
    assert result.returncode != 0
    assert "combination_coverage: FAIL" in result.stdout
```

- [ ] **Step 3: Add failing tests for unexplained unreachable interactions, missing decision rules, forged coverage proof, cross-group over-testing and multi-fault negative cases**

Each test must assert the specific `combination_coverage: FAIL` message rather than only checking a non-zero exit code.

- [ ] **Step 4: Run focused tests and verify RED**

Run:

```bash
rtk env PYTHONDONTWRITEBYTECODE=1 /Users/xiuliu/miniconda3/bin/python3 -m pytest tests/test_validators.py -q -p no:cacheprovider
```

Expected: the new tests fail because no combination validator exists.

### Task 2: Implement the combination model and release gate

**Files:**
- Create: `scripts/lib/combination_model.py`
- Create: `scripts/validate_combination_coverage.py`
- Modify: `scripts/validate_all.py`
- Modify: `contracts/test_policy.schema.json`
- Test: `tests/test_validators.py`

- [ ] **Step 1: Implement factor/level, constraint and assignment validation**

Expose focused functions:

```python
def parse_model(policy: dict, errors: list[str]) -> CombinationModel: ...
def assignment_satisfies(assignment: dict[str, str], constraints: list[dict]) -> bool: ...
def derive_required_targets(model: CombinationModel, errors: list[str]) -> dict[str, dict]: ...
def case_coverage(case: dict, targets: dict[str, dict]) -> set[str]: ...
```

Support `forbidden` and `requires` constraints. Reject missing IDs, unknown factor/level references, duplicate IDs and constraints without reasons.

- [ ] **Step 2: Derive group-scoped 1-wise, pairwise, three-wise and full-cartesian targets**

Generate combinations only inside `interaction_groups`. A target is eligible only if it can be extended to a complete assignment satisfying constraints. `decision-table` consumes explicit `decision_rules` instead of generating cross products.

- [ ] **Step 3: Enforce coverage and anti-over-testing invariants**

Require all mandatory interactions and decision rules to be covered by selected cases. Count a selected case as valuable when it has a unique obligation, interaction or decision rule; otherwise require `redundancy_reason`. Reject cross-group `interaction_ids`, forged `coverage_proof`, unproved exclusions and multiple `primary_fault` values without a risk justification.

- [ ] **Step 4: Register the gate immediately after selection**

```python
CHECKS = [
    ...,
    "validate_selection.py",
    "validate_combination_coverage.py",
    "validate_content.py",
    ...,
]
```

- [ ] **Step 5: Upgrade the policy schema to version 2**

Require `combination_model`; remove the global `combination_strategy`; extend candidate cases with `factor_levels`, `interaction_ids`, `decision_rule_ids`, `estimated_cost`, and `primary_fault`.

- [ ] **Step 6: Run focused tests and verify GREEN**

Run the command from Task 1. Expected: all focused tests pass.

- [ ] **Step 7: Commit**

```bash
rtk git add contracts/test_policy.schema.json scripts/lib/combination_model.py scripts/validate_combination_coverage.py scripts/validate_all.py tests
rtk git commit -m "feat: enforce constrained interaction coverage"
```

### Task 3: Add deterministic combination generation and contract import

**Files:**
- Create: `scripts/generate_combinations.py`
- Create: `scripts/lib/contract_import.py`
- Create: `scripts/import_api_contract.py`
- Create: `tests/contracts/openapi-user.json`
- Create: `tests/contracts/user.proto`
- Create: `tests/test_contract_import.py`

- [ ] **Step 1: Write failing OpenAPI import tests**

Assert that query/header/path and requestBody object fields become factors with stable IDs and semantic levels for required, enum, range and length constraints. Include a local `$ref` test.

- [ ] **Step 2: Write failing protobuf import tests**

Assert scalar, enum, optional, repeated and oneof fields become stable factors and structural constraints. Do not expect business permissions or state rules to be inferred.

- [ ] **Step 3: Write failing generation tests**

Use a model with one forbidden pair and assert the generator:

- never emits the forbidden pair;
- covers every required valid pair;
- emits no cross-group pair;
- returns the same assignments on repeated runs;
- stops with an explicit split-group error when the search limit is exceeded.

- [ ] **Step 4: Implement contract importers**

`import_openapi_json()` resolves inline schemas and local JSON pointers. `import_proto_source()` uses a bounded structural parser for messages, scalar/enum fields, labels and oneof blocks; unsupported constructs must be reported, not silently ignored.

- [ ] **Step 5: Implement deterministic greedy set-cover generation**

Build valid assignments in stable factor/level order, calculate required target coverage, and select by:

```text
highest uncovered risk weight
then lowest estimated cost
then stable assignment fingerprint
```

- [ ] **Step 6: Add CLI interfaces**

```text
python3 scripts/import_api_contract.py --format openapi --input spec.json --operation-id createUser
python3 scripts/import_api_contract.py --format proto --input user.proto --message CreateUserRequest
python3 scripts/generate_combinations.py --policy tests/.../测试策略.json
```

CLIs write JSON to stdout unless `--output` is explicitly supplied.

- [ ] **Step 7: Run tests and commit**

```bash
rtk env PYTHONDONTWRITEBYTECODE=1 /Users/xiuliu/miniconda3/bin/python3 -m pytest tests/test_contract_import.py -q -p no:cacheprovider
rtk git add scripts tests/contracts tests/test_contract_import.py
rtk git commit -m "feat: generate constrained contract combinations"
```

### Task 4: Add interaction execution facts and efficiency metrics

**Files:**
- Modify: `contracts/execution_evidence.schema.json`
- Create: `scripts/validate_efficiency_metrics.py`
- Modify: `scripts/validate_evidence_integrity.py`
- Modify: `scripts/validate_all.py`
- Modify: `tests/fixtures/make_fixtures.py`
- Modify: `tests/test_validators.py`

- [ ] **Step 1: Write failing tests for forged interaction results and efficiency numbers**

Cover unknown supporting cases, passed interactions backed by failed cases, incorrect candidate/selected/executed counts, non-zero valueless selected cases, incorrect reduction rate, negative duration/Token/tool counts and release pass with missing efficiency metrics.

- [ ] **Step 2: Verify RED**

Run the focused validator tests and confirm failures occur because the metrics gate is absent.

- [ ] **Step 3: Upgrade execution evidence to schema version 2**

Require `interaction_results` and `efficiency_metrics` with the fields defined in the design spec.

- [ ] **Step 4: Cross-check interaction execution facts**

For every required interaction and decision rule, require a current-scope result backed by a selected case whose case result passed. Reject unknown, excluded or failed support.

- [ ] **Step 5: Implement efficiency validation**

Derive candidate, selected and executed counts from policy/execution facts. Calculate:

```python
expected_reduction = round(1 - selected_cases / baseline_cases, 4) if baseline_cases else 0.0
```

All external counters must be non-negative integers. `valueless_selected_cases` must equal the validator-derived count and be zero for release pass.

- [ ] **Step 6: Register the gate before adaptive stop, run tests and commit**

```bash
rtk git add contracts/execution_evidence.schema.json scripts tests
rtk git commit -m "feat: verify interaction and efficiency evidence"
```

### Task 5: Build the independent mutation benchmark

**Files:**
- Create: `contracts/quality_benchmark.schema.json`
- Create: `benchmarks/manifest.json`
- Create: `scripts/lib/benchmark_mutations.py`
- Create: `scripts/run_quality_benchmark.py`
- Create: `tests/test_quality_benchmark.py`

- [ ] **Step 1: Write failing runner tests**

Test one valid sample, one killed mutation, one survived mutation, one critical survived mutation, one equivalent mutation excluded from the denominator, and threshold failure behavior.

- [ ] **Step 2: Implement generic mutation operators**

Operators mutate temporary JSON/Markdown copies only. Use service-agnostic operators named in the design, with no concrete business error codes or dependency names.

- [ ] **Step 3: Implement runner and metrics**

Execute `validate_all.py` for every sample and derive:

```python
mutation_score = killed / non_equivalent_mutations
false_reject_rate = false_rejects / valid_total
critical_escape_rate = critical_survived / critical_mutations
```

Return non-zero when manifest thresholds fail. JSON output contains each sample result and aggregate metrics.

- [ ] **Step 4: Seed the manifest with current passing fixture and critical mutations**

Require zero false rejects, zero critical escapes and 100% kill rate for the small built-in corpus.

- [ ] **Step 5: Run tests, run the benchmark and commit**

```bash
rtk env PYTHONDONTWRITEBYTECODE=1 /Users/xiuliu/miniconda3/bin/python3 -m pytest tests/test_quality_benchmark.py -q -p no:cacheprovider
rtk env PYTHONDONTWRITEBYTECODE=1 /Users/xiuliu/miniconda3/bin/python3 scripts/run_quality_benchmark.py benchmarks/manifest.json
rtk git add benchmarks contracts scripts tests
rtk git commit -m "feat: add mutation quality benchmark"
```

### Task 6: Add CI and staged benchmark execution

**Files:**
- Create: `.github/workflows/quality-gates.yml`
- Create: `benchmarks/README.md`
- Modify: `docs/release.md`

- [ ] **Step 1: Add PR/push quality job**

Run fixture generation, pytest, valid fixture gate, docs sync, Codex plugin validation and fast benchmark.

- [ ] **Step 2: Add nightly scheduled job**

Run contract importer/generator samples and the full benchmark manifest. Upload benchmark JSON as an artifact without secrets.

- [ ] **Step 3: Document public benchmark scope**

Explain that the public synthetic benchmark verifies only the bundled samples and mutation operators and does not prove real-project effectiveness.

- [ ] **Step 4: Validate workflow syntax as data and commit**

Use Python/YAML tooling already available in the environment if present; otherwise inspect required GitHub workflow keys with a focused standard-library test.

### Task 7: Synchronize Skills, templates, manifests and version

**Files:**
- Modify: `skills/api-blackbox-tester/SKILL.md`
- Modify: `skills/api-blackbox-test-planner/SKILL.md`
- Modify: `skills/api-blackbox-test-reviewer/SKILL.md`
- Modify: `skills/api-blackbox-test-executor/SKILL.md`
- Modify: `skills/api-blackbox-test-reporter/SKILL.md`
- Modify: `skills/api-blackbox-test-*/references/*.md`
- Modify: `skills/api-blackbox-test-*/agents/openai.yaml`
- Modify: `commands/*.md`
- Modify: `README.md`
- Modify: `docs/architecture.md`
- Modify: `docs/usage.md`
- Modify: `docs/release.md`
- Modify: `.codex-plugin/plugin.json`
- Modify: `.claude-plugin/plugin.json`
- Modify: `CHANGELOG.md`
- Modify: `scripts/validate_docs_sync.py`

- [ ] **Step 1: Write docs-sync requirements first and verify RED**

Require exact terms for constrained interaction groups, effective-interaction coverage, decision-rule coverage, mutation score, false reject, critical escape and efficiency metrics across both platform surfaces.

- [ ] **Step 2: Update behavior instructions and templates**

Replace any wording that implies global pairwise. Require group-scoped strategies, constraints, coverage proof, interaction execution results and efficiency metrics.

- [ ] **Step 3: Bump both manifests and README badge to 0.10.0**

Add an unreleased 0.10.0 changelog entry describing the breaking machine fact schema upgrade.

- [ ] **Step 4: Run docs sync and both plugin validators**

Expected: all pass.

### Task 8: Full verification and branch completion

**Files:**
- Modify: generated fixture artifacts under `tests/fixtures/`

- [ ] **Step 1: Regenerate fixtures**

```bash
rtk env PYTHONDONTWRITEBYTECODE=1 /Users/xiuliu/miniconda3/bin/python3 tests/fixtures/make_fixtures.py
```

- [ ] **Step 2: Run the full test suite**

```bash
rtk env PYTHONDONTWRITEBYTECODE=1 /Users/xiuliu/miniconda3/bin/python3 -m pytest -q -p no:cacheprovider
```

Expected: zero failures.

- [ ] **Step 3: Run release gates**

```bash
rtk env PYTHONDONTWRITEBYTECODE=1 /Users/xiuliu/miniconda3/bin/python3 scripts/validate_all.py tests/fixtures/pass_full
rtk env PYTHONDONTWRITEBYTECODE=1 /Users/xiuliu/miniconda3/bin/python3 scripts/validate_docs_sync.py
rtk env PYTHONDONTWRITEBYTECODE=1 /Users/xiuliu/miniconda3/bin/python3 scripts/run_quality_benchmark.py benchmarks/manifest.json
rtk env PYTHONDONTWRITEBYTECODE=1 /Users/xiuliu/miniconda3/bin/python3 /Users/xiuliu/.codex/skills/.system/plugin-creator/scripts/validate_plugin.py .
rtk claude plugin validate .
rtk git diff --check
```

Expected: every command exits 0.

- [ ] **Step 4: Review scope and commit final synchronization**

```bash
rtk git status --short --branch
rtk git diff --stat main...HEAD
rtk git add -A
rtk git commit -m "feat: add constrained combination quality governance"
```
