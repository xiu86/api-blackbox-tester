from __future__ import annotations

import json
import shutil
from copy import deepcopy
from pathlib import Path


ROOT = Path(__file__).resolve().parent


IMPACT = {
    "schema_version": 2,
    "scope_version": 1,
    "analysis_commit": "fixture-pass-full",
    "analysis_sources": ["代码 diff", "路由定义"],
    "analysis_baseline": {
        "base_commit": "fixture-base",
        "head_commit": "fixture-pass-full",
        "diff_fingerprint": "sha256:fixture-pass-full-diff",
        "changed_paths": ["api/user.go"],
        "changed_symbols": ["api/user.go:updateUser"],
        "change_atom_ids": ["CHG-001"],
        "evidence_ref": "测试方案.md#变更代码影响接口清单",
    },
    "discovery_planes": [
        {
            "id": "PLANE-ENTRY",
            "type": "entrypoint",
            "status": "completed",
            "candidate_ids": ["CAND-001"],
            "evidence_refs": ["测试方案.md#结构化路由影响分析"],
            "reason": "路由入口已与变更符号完成映射",
        },
        {
            "id": "PLANE-CALL",
            "type": "call_graph",
            "status": "completed",
            "candidate_ids": ["CAND-001", "CAND-002"],
            "evidence_refs": ["测试方案.md#变更代码影响接口清单"],
            "reason": "正向与反向调用关系已检查",
        },
        {
            "id": "PLANE-DATA",
            "type": "data",
            "status": "completed",
            "candidate_ids": ["CAND-001"],
            "evidence_refs": ["测试方案.md#测试数据计划"],
            "reason": "用户数据读写与副作用已检查",
        },
        {
            "id": "PLANE-STATE",
            "type": "state",
            "status": "completed",
            "candidate_ids": ["CAND-002"],
            "evidence_refs": ["测试方案.md#接口编排/集成测试"],
            "reason": "创建后查询状态路径已检查",
        },
        {
            "id": "PLANE-INFRA",
            "type": "infrastructure",
            "status": "not_applicable",
            "candidate_ids": [],
            "evidence_refs": ["测试方案.md#影响范围初判"],
            "reason": "本 fixture 不涉及缓存、配置或共享权限组件",
        },
        {
            "id": "PLANE-ASYNC",
            "type": "async",
            "status": "not_applicable",
            "candidate_ids": [],
            "evidence_refs": ["测试方案.md#接口编排/集成测试"],
            "reason": "本 fixture 没有消息、回调或定时任务",
        },
        {
            "id": "PLANE-CONSUMER",
            "type": "consumer_contract",
            "status": "completed",
            "candidate_ids": ["CAND-002"],
            "evidence_refs": ["测试方案.md#跨接口一致性测试"],
            "reason": "创建与查询消费者契约已核对",
        },
        {
            "id": "PLANE-RUNTIME",
            "type": "runtime_history",
            "status": "completed",
            "candidate_ids": ["CAND-001", "CAND-002"],
            "evidence_refs": ["测试用例评审.md#变更代码影响接口清单评审"],
            "reason": "已有测试与独立评审结果已核对",
        },
    ],
    "impact_candidates": [
        {
            "id": "CAND-001",
            "target": "POST /api/users",
            "discovered_by": ["PLANE-ENTRY", "PLANE-CALL", "PLANE-DATA"],
            "path_edge_ids": ["EDGE-001"],
            "disposition": "required",
            "impact_node_id": "IMP-001",
            "ring": "R1",
            "critical": True,
            "confidence": "high",
            "observable_effects": ["HTTP 契约变化", "用户数据写入"],
            "reason": "直接暴露变更处理器并产生数据库副作用",
            "evidence_refs": ["测试方案.md#变更代码影响接口清单"],
        },
        {
            "id": "CAND-002",
            "target": "GET /api/users/{id}",
            "discovered_by": ["PLANE-CALL", "PLANE-STATE", "PLANE-CONSUMER"],
            "path_edge_ids": ["EDGE-001", "EDGE-002"],
            "disposition": "required",
            "impact_node_id": "IMP-002",
            "ring": "R2",
            "critical": False,
            "confidence": "high",
            "observable_effects": ["创建后查询结果一致性"],
            "reason": "共享用户数据并参与创建后查询旅程",
            "evidence_refs": ["测试方案.md#接口编排/集成测试"],
        },
    ],
    "change_atoms": [
        {
            "id": "CHG-001",
            "path": "api/user.go",
            "symbol": "updateUser",
            "direction": "api_contract",
            "semantic_change": True,
            "risk_flags": ["write"],
        }
    ],
    "impact_nodes": [
        {
            "id": "IMP-001",
            "candidate_id": "CAND-001",
            "type": "interface",
            "target": "POST /api/users",
            "ring": "R1",
            "ring_rule": "直接暴露变更处理器",
            "required": True,
            "critical": True,
            "confidence": "high",
            "observable_effects": ["HTTP 契约变化", "用户数据写入"],
            "applicable_edge_types": ["CLIENT_DEPENDS"],
            "reason": "changed handler",
        }
    ],
    "impact_edges": [
        {
            "id": "EDGE-001",
            "source": "CHG-001",
            "target": "IMP-001",
            "type": "EXPOSES_ROUTE",
            "boundary_ring": "R1",
            "active": True,
            "evidence_ref": "测试方案.md#变更代码影响接口清单",
        }
    ],
    "frontier_closure": [
        {
            "id": "FRONTIER-001",
            "source": "IMP-001",
            "edge_type": "CLIENT_DEPENDS",
            "status": "expanded",
            "critical": True,
            "target_candidate_ids": ["CAND-002"],
            "evidence_refs": ["测试方案.md#接口编排/集成测试"],
            "reason": "继续扩展到创建后查询消费者",
        },
        {
            "id": "FRONTIER-002",
            "source": "IMP-002",
            "edge_type": "CLIENT_DEPENDS",
            "status": "closed",
            "critical": False,
            "target_candidate_ids": [],
            "evidence_refs": ["测试用例评审.md#变更代码影响接口清单评审"],
            "reason": "独立复核未发现更远的可观察消费者",
        },
    ],
    "reconciliation": {
        "status": "completed",
        "primary_candidate_ids": ["CAND-001", "CAND-002"],
        "secondary_candidate_ids": ["CAND-001", "CAND-002"],
        "unmerged_candidate_ids": [],
        "unresolved_candidate_ids": [],
        "evidence_refs": ["测试用例评审.md#变更代码影响接口清单评审"],
    },
    "blast_radius": {
        "confirmed_max_ring": "R2",
        "mandatory_search_ring": "R0",
        "required_test_ring": "R2",
        "unresolved_impacts": [],
        "confidence": "high",
    },
}


POLICY = {
    "schema_version": 2,
    "scope_version": 1,
    "policy_tier": "T2",
    "max_ring": "R2",
    "hard_triggers": [],
    "combination_model": {
        "factors": [
            {
                "id": "F-TOKEN",
                "parameter": "Authorization",
                "source": "header",
                "levels": [
                    {"id": "L-TOKEN-PRESENT", "class": "valid", "representative": "Bearer <TOKEN>"},
                    {"id": "L-TOKEN-ABSENT", "class": "business_invalid", "representative": "<omitted>"},
                ],
            },
            {
                "id": "F-NAME",
                "parameter": "name",
                "source": "body",
                "levels": [
                    {"id": "L-NAME-VALID", "class": "valid", "representative": "codex_api_test_user"},
                    {"id": "L-NAME-MISSING", "class": "format_invalid", "representative": "<omitted>"},
                ],
            },
        ],
        "constraints": [
            {
                "id": "CONSTRAINT-SINGLE-FAULT",
                "type": "forbidden",
                "assignments": {"F-TOKEN": "L-TOKEN-ABSENT", "F-NAME": "L-NAME-MISSING"},
                "reason": "负向契约用例一次只引入一个主要故障",
                "evidence_ref": "测试方案.md#风险驱动用例生成矩阵",
            }
        ],
        "interaction_groups": [
            {
                "id": "GROUP-CREATE-IDENTITY",
                "factor_ids": ["F-TOKEN", "F-NAME"],
                "strategy": "pairwise",
                "strength": 2,
                "risk": "high",
                "required": True,
                "reason": "创建用户的鉴权与请求契约共同决定可观察结果",
            }
        ],
        "required_interactions": [
            {
                "id": "INT-CREATE-VALID",
                "group_id": "GROUP-CREATE-IDENTITY",
                "assignments": {"F-TOKEN": "L-TOKEN-PRESENT", "F-NAME": "L-NAME-VALID"},
                "risk": "high",
                "required": True,
            },
            {
                "id": "INT-CREATE-MISSING-NAME",
                "group_id": "GROUP-CREATE-IDENTITY",
                "assignments": {"F-TOKEN": "L-TOKEN-PRESENT", "F-NAME": "L-NAME-MISSING"},
                "risk": "high",
                "required": True,
            },
            {
                "id": "INT-CREATE-NO-TOKEN",
                "group_id": "GROUP-CREATE-IDENTITY",
                "assignments": {"F-TOKEN": "L-TOKEN-ABSENT", "F-NAME": "L-NAME-VALID"},
                "risk": "high",
                "required": True,
            },
        ],
        "decision_rules": [
            {
                "id": "RULE-NO-TOKEN-401",
                "group_id": "GROUP-CREATE-IDENTITY",
                "when": {"F-TOKEN": "L-TOKEN-ABSENT"},
                "expected": "HTTP 401 and no database write",
                "required": True,
            }
        ],
        "excluded_interactions": [
            {
                "id": "EXCLUDED-MULTI-FAULT",
                "group_id": "GROUP-CREATE-IDENTITY",
                "assignments": {"F-TOKEN": "L-TOKEN-ABSENT", "F-NAME": "L-NAME-MISSING"},
                "constraint_id": "CONSTRAINT-SINGLE-FAULT",
                "reason": "已拆为两个单故障用例，避免错误优先级污染契约 Oracle",
                "evidence_ref": "测试方案.md#风险驱动用例生成矩阵",
            }
        ],
        "coverage_proof": {
            "required_interactions": 3,
            "covered_interactions": 3,
            "required_decision_rules": 1,
            "covered_decision_rules": 1,
            "excluded_interactions": 1,
            "uncovered_ids": [],
        },
    },
    "coverage_obligations": [
        {"id": "OBL-CONTRACT-001", "type": "contract", "impact_ids": ["IMP-001"], "required": True, "risk": "high"},
        {"id": "OBL-DB-001", "type": "side_effect", "impact_ids": ["IMP-001"], "required": True, "risk": "high"},
    ],
    "candidate_cases": [
        {
            "id": "API-001",
            "fingerprint": "POST:/api/users:valid-name",
            "obligation_ids": ["OBL-CONTRACT-001", "OBL-DB-001"],
            "factor_levels": {"F-TOKEN": "L-TOKEN-PRESENT", "F-NAME": "L-NAME-VALID"},
            "interaction_ids": ["INT-CREATE-VALID"],
            "decision_rule_ids": [],
            "estimated_cost": 3,
            "primary_fault": "",
            "selected": True,
            "redundancy_reason": "",
        }
    ],
    "excluded_cases": [],
    "stop_conditions": {
        "mandatory_obligations_complete": True,
        "required_ring_reached": True,
        "no_unresolved_critical_impacts": True,
        "no_unhandled_runtime_impacts": True,
        "evidence_integrity": True,
    },
}


EVIDENCE = {
    "schema_version": 2,
    "scope_version": 1,
    "case_results": [
        {
            "case_id": "API-001",
            "status": "passed",
            "reason": "",
            "evidence_refs": ["执行记录.md#单接口请求记录"],
        }
    ],
    "requests": [
        {
            "case_id": "API-001",
            "method": "POST",
            "target": "/api/users",
            "status": 201,
            "passed": True,
            "evidence_ref": "执行记录.md#单接口请求记录",
        }
    ],
    "assertions": [
        {
            "id": "ASSERT-001",
            "case_id": "API-001",
            "type": "status",
            "expected": "201",
            "actual": "201",
            "passed": True,
            "evidence_ref": "执行记录.md#单接口请求记录",
        }
    ],
    "db_checks": [
        {
            "id": "DB-001",
            "case_id": "API-001",
            "expected": "1 行",
            "actual": "1 行",
            "passed": True,
            "evidence_ref": "执行记录.md#DB 验证记录",
        }
    ],
    "obligation_results": [
        {
            "obligation_id": "OBL-CONTRACT-001",
            "case_ids": ["API-001"],
            "status": "passed",
            "evidence_refs": ["执行记录.md#单接口请求记录"],
        },
        {
            "obligation_id": "OBL-DB-001",
            "case_ids": ["API-001"],
            "status": "passed",
            "evidence_refs": ["执行记录.md#DB 验证记录"],
        },
    ],
    "interaction_results": [
        {
            "target_id": "INT-CREATE-VALID",
            "target_type": "interaction",
            "case_ids": ["API-001"],
            "status": "passed",
            "evidence_refs": ["执行记录.md#单接口请求记录"],
        }
    ],
    "executed_max_ring": "R2",
    "new_runtime_impacts": [],
    "expansion_events": [],
    "test_campaign_status": "completed_pass",
    "release_decision": "pass",
    "report_counts": {"planned": 1, "executed": 1, "passed": 1, "failed": 0, "skipped": 0, "blocked": 0, "not_executed": 0},
    "reliability": {"coverage": 90, "evidence": 90, "overall": 90},
    "efficiency_metrics": {
        "candidate_cases": 4,
        "selected_cases": 4,
        "executed_cases": 4,
        "baseline_cases": 6,
        "valueless_selected_cases": 0,
        "test_reduction_rate": 0.3333,
        "duration_ms": 1200,
        "input_tokens": 1000,
        "output_tokens": 500,
        "model_calls": 4,
        "http_requests": 4,
        "grpc_requests": 0,
        "db_operations": 3,
        "mcp_calls": 3,
        "retry_count": 0,
        "expansion_count": 0,
        "manual_minutes": 0,
    },
}

IMPACT["impact_nodes"].append(
    {
        "id": "IMP-002",
        "candidate_id": "CAND-002",
        "type": "interface",
        "target": "GET /api/users/{id}",
        "ring": "R2",
        "ring_rule": "同一服务内共享数据和业务旅程",
        "required": True,
        "critical": False,
        "confidence": "high",
        "observable_effects": ["创建后查询结果一致性"],
        "applicable_edge_types": ["CLIENT_DEPENDS"],
        "reason": "create then query journey",
    }
)
IMPACT["impact_edges"].append(
    {
        "id": "EDGE-002",
        "source": "IMP-001",
        "target": "IMP-002",
        "type": "CLIENT_DEPENDS",
        "boundary_ring": "R2",
        "active": True,
        "evidence_ref": "测试方案.md#接口编排/集成测试",
    }
)

POLICY["coverage_obligations"].extend(
    [
        {"id": "OBL-BOUNDARY-001", "type": "boundary", "impact_ids": ["IMP-001"], "required": True, "risk": "high"},
        {"id": "OBL-AUTH-001", "type": "authorization", "impact_ids": ["IMP-001"], "required": True, "risk": "high"},
        {"id": "OBL-CONSISTENCY-001", "type": "cross_interface", "impact_ids": ["IMP-002"], "required": True, "risk": "medium"},
    ]
)
POLICY["candidate_cases"].extend(
    [
        {
            "id": "BND-001",
            "fingerprint": "POST:/api/users:missing-name",
            "obligation_ids": ["OBL-BOUNDARY-001"],
            "factor_levels": {"F-TOKEN": "L-TOKEN-PRESENT", "F-NAME": "L-NAME-MISSING"},
            "interaction_ids": ["INT-CREATE-MISSING-NAME"],
            "decision_rule_ids": [],
            "estimated_cost": 3,
            "primary_fault": "F-NAME:L-NAME-MISSING",
            "selected": True,
            "redundancy_reason": "",
        },
        {
            "id": "SEC-001",
            "fingerprint": "POST:/api/users:no-token",
            "obligation_ids": ["OBL-AUTH-001"],
            "factor_levels": {"F-TOKEN": "L-TOKEN-ABSENT", "F-NAME": "L-NAME-VALID"},
            "interaction_ids": ["INT-CREATE-NO-TOKEN"],
            "decision_rule_ids": ["RULE-NO-TOKEN-401"],
            "estimated_cost": 3,
            "primary_fault": "F-TOKEN:L-TOKEN-ABSENT",
            "selected": True,
            "redundancy_reason": "",
        },
        {
            "id": "API-002",
            "fingerprint": "GET:/api/users/{id}:created-user",
            "obligation_ids": ["OBL-CONSISTENCY-001"],
            "factor_levels": {},
            "interaction_ids": [],
            "decision_rule_ids": [],
            "estimated_cost": 1,
            "primary_fault": "",
            "selected": True,
            "redundancy_reason": "",
        },
    ]
)

EVIDENCE["case_results"].extend(
    [
        {"case_id": "BND-001", "status": "passed", "reason": "", "evidence_refs": ["执行记录.md#单接口请求记录"]},
        {"case_id": "SEC-001", "status": "passed", "reason": "", "evidence_refs": ["执行记录.md#单接口请求记录"]},
        {"case_id": "API-002", "status": "passed", "reason": "", "evidence_refs": ["执行记录.md#单接口请求记录"]},
    ]
)
EVIDENCE["requests"].extend(
    [
        {"case_id": "BND-001", "method": "POST", "target": "/api/users", "status": 400, "passed": True, "evidence_ref": "执行记录.md#单接口请求记录"},
        {"case_id": "SEC-001", "method": "POST", "target": "/api/users", "status": 401, "passed": True, "evidence_ref": "执行记录.md#单接口请求记录"},
        {"case_id": "API-002", "method": "GET", "target": "/api/users/1", "status": 200, "passed": True, "evidence_ref": "执行记录.md#单接口请求记录"},
    ]
)
EVIDENCE["assertions"].extend(
    [
        {"id": "ASSERT-002", "case_id": "BND-001", "type": "status", "expected": "400", "actual": "400", "passed": True, "evidence_ref": "执行记录.md#单接口请求记录"},
        {"id": "ASSERT-003", "case_id": "SEC-001", "type": "status", "expected": "401", "actual": "401", "passed": True, "evidence_ref": "执行记录.md#单接口请求记录"},
        {"id": "ASSERT-004", "case_id": "API-002", "type": "status", "expected": "200", "actual": "200", "passed": True, "evidence_ref": "执行记录.md#单接口请求记录"},
    ]
)
EVIDENCE["db_checks"].extend(
    [
        {"id": "DB-002", "case_id": "BND-001", "expected": "0 行", "actual": "0 行", "passed": True, "evidence_ref": "执行记录.md#DB 验证记录"},
        {"id": "DB-003", "case_id": "SEC-001", "expected": "0 行", "actual": "0 行", "passed": True, "evidence_ref": "执行记录.md#DB 验证记录"},
    ]
)
EVIDENCE["obligation_results"].extend(
    [
        {"obligation_id": "OBL-BOUNDARY-001", "case_ids": ["BND-001"], "status": "passed", "evidence_refs": ["执行记录.md#单接口请求记录", "执行记录.md#DB 验证记录"]},
        {"obligation_id": "OBL-AUTH-001", "case_ids": ["SEC-001"], "status": "passed", "evidence_refs": ["执行记录.md#单接口请求记录", "执行记录.md#DB 验证记录"]},
        {"obligation_id": "OBL-CONSISTENCY-001", "case_ids": ["API-002"], "status": "passed", "evidence_refs": ["执行记录.md#单接口请求记录"]},
    ]
)
EVIDENCE["interaction_results"].extend(
    [
        {
            "target_id": "INT-CREATE-MISSING-NAME",
            "target_type": "interaction",
            "case_ids": ["BND-001"],
            "status": "passed",
            "evidence_refs": ["执行记录.md#单接口请求记录"],
        },
        {
            "target_id": "INT-CREATE-NO-TOKEN",
            "target_type": "interaction",
            "case_ids": ["SEC-001"],
            "status": "passed",
            "evidence_refs": ["执行记录.md#单接口请求记录"],
        },
        {
            "target_id": "RULE-NO-TOKEN-401",
            "target_type": "decision_rule",
            "case_ids": ["SEC-001"],
            "status": "passed",
            "evidence_refs": ["执行记录.md#单接口请求记录", "执行记录.md#DB 验证记录"],
        },
    ]
)
EVIDENCE["report_counts"] = {"planned": 4, "executed": 4, "passed": 4, "failed": 0, "skipped": 0, "blocked": 0, "not_executed": 0}


PLAN = """# 测试方案

**结构化路由影响分析**
| 分析方式 | 工具或来源 | 是否可用 | 结构化输出 | 置信度 | 兜底方式 |
| --- | --- | --- | --- | --- | --- |
| 结构化路由分析工具优先 | 当前项目未提供可用结构化路由分析工具 | 否 | 不适用 | 中 | 代码 diff + 路由定义 + API 文档 + Agent 推理 |

**变更代码影响接口清单**
| 变更文件/符号 | 变更类型 | 直接影响接口 | 间接受影响接口/逻辑类似接口 | 调用方/消费者/任务 | 影响依据 | 是否纳入测试范围 | 覆盖方式 | 置信度 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| api/user.go:updateUser | 修改 | POST /api/users | GET /api/users/{id} | Web 用户中心 | diff+route | 是 | API-001/MATRIX-001/SCENE-001 | 高 |

**测试范围**
- 范围内：POST /api/users、GET /api/users/{id}
- 范围外：无
- 假设：测试环境可访问

**影响范围初判**
| 影响ID | 来源 | 证据来源 | 置信度 | 影响类型 | 影响对象 | 风险等级 | 测试覆盖方式 | 关联用例/矩阵/链路 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| IMP-001 | 代码变更 | api/user.go | 高 | 接口契约 | POST /api/users | 高 | API-001 | MATRIX-001 |

**风险圈层策略摘要**
| scope_version | Change Atom 数 | 爆炸半径 | 策略等级 | 最大圈层 | 硬触发器 | 必测覆盖义务数 | 候选用例数 | 选中用例数 | 组合策略 |
| --- | ---: | --- | --- | --- | --- | ---: | ---: | ---: | --- |
| 1 | 1 | R2 | T2 | R2 | 无 | 5 | 4 | 4 | equivalence |

**业务场景拆解**
| 场景ID | 需求/业务规则来源 | 业务场景 | 用户/角色 | 前置状态/数据 | 主流程 | 分支/异常/边界点 | 风险等级 | 关联接口/链路 | 关联用例/矩阵 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SCN-001 | REQ-001 | 创建用户 | 管理员 | token 有效 | 提交用户资料 | 缺失 name、重复提交 | 高 | POST /api/users | API-001/MATRIX-001 |

**风险驱动用例生成矩阵**
| 场景ID | 风险类型 | 是否适用 | 用例ID | 不适用依据 | 风险等级 |
| --- | --- | --- | --- | --- | --- |
| SCN-001 | 正常路径 | 是 | API-001 | - | 高 |
| SCN-001 | 边界/异常 | 是 | BND-001 | - | 高 |
| SCN-001 | 权限/安全 | 是 | SEC-001 | - | 高 |
| SCN-001 | 跨接口一致性 | 是 | API-002 | - | 中 |

**约束组合覆盖证明**
| 交互组 ID | factor | 约束/证据 | 组内策略/强度 | 必测有效交互 | 必测决策规则 | 选中用例 | 未覆盖/排除依据 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| GROUP-CREATE-IDENTITY | F-TOKEN,F-NAME | CONSTRAINT-SINGLE-FAULT/测试方案.md#风险驱动用例生成矩阵 | pairwise/2 | 3/3 | 1/1 | API-001,BND-001,SEC-001 | EXCLUDED-MULTI-FAULT |

**接口 x 字段语义等价类矩阵**
| 矩阵单元 ID | 接口 | 字段 | 字段语义 | 等价类/取值类别 | 代表值或构造方式 | 必测级别 | 关联用例 ID | 预期响应/错误 | DB/副作用预期 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MATRIX-001 | POST /api/users | name | 用户名 | 有效字符串 | codex_api_test_user | 必测 | API-001 | 201 | users 新增 |
| MATRIX-002 | POST /api/users | name | 用户名 | 缺失 | omit name | 必测 | BND-001 | 400 | 不新增 |
| MATRIX-003 | POST /api/users | token | 管理员身份 | 缺失 | omit Authorization | 必测 | SEC-001 | 401 | 不新增 |

**场景 x 边界/异常覆盖矩阵**
| 覆盖单元 ID | 场景ID | 覆盖类型 | 输入/状态组合 | 边界值或反例 | 必测级别 | 关联用例 ID | 预期响应/错误 | DB/副作用预期 | 豁免依据 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SCENE-001 | SCN-001 | 正常 | 合法 name | codex_api_test_user | 必测 | API-001 | 201 | users 新增 | - |
| SCENE-002 | SCN-001 | 边界 | 缺失 name | omit name | 必测 | BND-001 | 400 | 不新增 | - |
| SCENE-003 | SCN-001 | 权限 | 缺失 token | omit Authorization | 必测 | SEC-001 | 401 | 不新增 | - |

**测试用例**
| ID | 场景 | 前置数据 | 请求 | 预期响应 | 预期数据库状态 |
| --- | --- | --- | --- | --- | --- |
| API-001 | 创建用户 | 管理员 token | POST /api/users | 201 | users 存在 |
| BND-001 | 缺失用户名 | 管理员 token | POST /api/users without name | 400 | users 不新增 |
| SEC-001 | 未鉴权创建 | 无 token | POST /api/users | 401 | users 不新增 |
| API-002 | 创建后查询 | API-001 返回 id | GET /api/users/{id} | 200 | users 可见 |

**断言计划**
| 用例ID | 断言ID | 断言类型 | 预期 | 证据要求 |
| --- | --- | --- | --- | --- |
| API-001 | ASSERT-001 | 状态码 | 201 | curl 响应 |
| BND-001 | ASSERT-002 | 状态码 | 400 | curl 响应 + DB 无新增 |
| SEC-001 | ASSERT-003 | 状态码 | 401 | curl 响应 + DB 无新增 |
| API-002 | ASSERT-004 | 状态码 | 200 | curl 响应 |

**测试数据计划**
| 数据用途 | 表/集合 | 必填字段 | 构造或获取方式 | 清理方式 |
| --- | --- | --- | --- | --- |
| 创建用户 | users | name | codex_api_test_user | 逻辑删除 |

**跨接口一致性测试**
| 一致性 ID | 逻辑类似接口组 | 字段/业务规则 | 等价类覆盖 | 对比方式 | 关联用例 ID | 预期一致性 |
| --- | --- | --- | --- | --- | --- | --- |
| CONS-001 | POST /api/users, GET /api/users/{id} | name | 有效字符串 | 创建后查询 | API-001, API-002 | name 一致 |

**接口编排/集成测试**
| 链路 ID | 场景 | 接口顺序/依赖 | 是否包含非本次变更接口 | 数据提取与传递 | 预期结果 | DB 验证 |
| --- | --- | --- | --- | --- | --- | --- |
| FLOW-001 | 创建后查询 | POST -> GET | 是 | id | 查询到用户 | users 存在 |
"""


REVIEW = """# 测试用例评审

**结构化路由影响分析评审**
| 分析方式 | 工具或来源 | 是否可用 | 结构化输出 | 兜底方式 | 置信度 | 评审结论 | 缺口或退回项 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 结构化路由分析工具优先 | 当前项目未提供可用结构化路由分析工具 | 否 | 不适用 | 代码 diff + 路由定义 + API 文档 + Agent 推理 | 中 | 通过 | 无 |

**变更代码影响接口清单评审**
| 变更文件/符号 | 变更类型 | 直接影响接口 | 间接受影响接口/逻辑类似接口 | 调用方/消费者/任务 | 是否纳入测试范围 | 覆盖用例/矩阵/链路 | 评审结论 | 缺口或豁免依据 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| api/user.go:updateUser | 修改 | POST /api/users | GET /api/users/{id} | Web 用户中心 | 是 | API-001/MATRIX-001/FLOW-001 | 通过 | 无 |

**多角色评审结论矩阵**
| 角色 | 评审领域 | 结论 | 阻塞项 | 有条件通过项 | 必须退回 planner 项 | executor 关注项 |
| --- | --- | --- | --- | --- | --- | --- |
| 资深测试工程师 | 场景/边界 | 通过 | 无 | 无 | 无 | 执行 API-001 |
| 资深产品经理 | 需求/兼容 | 通过 | 无 | 无 | 无 | 校验 name 语义 |
| 资深软件工程师 | 变更影响/契约 | 通过 | 无 | 无 | 无 | 校验 DB |
| 安全工程师 | 鉴权/权限 | 通过 | 无 | 无 | 无 | 使用管理员 token |
| 测试证据审计员 | 证据/断言 | 通过 | 无 | 无 | 无 | 记录证据包 |

**角色冲突与裁决**
| 议题 | 分歧角色 | 分歧点 | 裁决结论 | 处理方式 | 责任阶段 |
| --- | --- | --- | --- | --- | --- |
| 无 | 无 | 无 | 无 | 无 | 无 |

**业务场景拆解评审**
| 场景ID | 评审结论 |
| --- | --- |
| SCN-001 | 通过 |

**场景 x 边界/异常覆盖矩阵评审**
| 覆盖单元 ID | 评审结论 |
| --- | --- |
| SCENE-001 | 通过 |

**接口 x 字段语义等价类矩阵评审**
| 矩阵单元 ID | 评审结论 |
| --- | --- |
| MATRIX-001 | 通过 |

**Anti-Happy-Path Gate**
| 接口/链路 | 风险等级 | 正常用例数 | 异常用例数 | 安全用例数 | 异常占比 | 是否达标 | 豁免理由 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| POST /api/users | 高 | 1 | 1 | 1 | 50% | 是 | 无 |

**约束组合覆盖复核**
| 交互组 ID | 组内策略/强度 | 风险依据 | 必测有效交互覆盖率 | 必测决策规则覆盖率 | 排除证据 | 结论 |
| --- | --- | --- | --- | --- | --- | --- |
| GROUP-CREATE-IDENTITY | pairwise/2 | 鉴权与请求契约共同决定结果 | 3/3=100% | 1/1=100% | CONSTRAINT-SINGLE-FAULT | 通过 |

**最终评审结果**
- 结果：通过
- 是否允许进入 executor：是
"""


EXECUTION = """# 执行记录

**影响范围覆盖核对**
| 影响ID | 影响对象 | 覆盖状态 | 覆盖用例/矩阵/链路 | 缺口 | 处理方式 |
| --- | --- | --- | --- | --- | --- |
| IMP-001 | POST /api/users | 已覆盖 | API-001/MATRIX-001 | 无 | 执行 |

**interaction_results**
| 目标 ID | 类型 | supporting case | 用例是否选中 | 用例结果 | 覆盖结论 | 证据路径 |
| --- | --- | --- | --- | --- | --- | --- |
| INT-CREATE-VALID | interaction | API-001 | 是 | 通过 | 通过 | 执行记录.md#单接口请求记录 |
| INT-CREATE-MISSING-NAME | interaction | BND-001 | 是 | 通过 | 通过 | 执行记录.md#单接口请求记录 |
| INT-CREATE-NO-TOKEN | interaction | SEC-001 | 是 | 通过 | 通过 | 执行记录.md#单接口请求记录 |
| RULE-NO-TOKEN-401 | decision_rule | SEC-001 | 是 | 通过 | 通过 | 执行记录.md#DB-验证记录 |

**efficiency_metrics**
| 候选 | 选中 | 执行 | 基线 | 无价值选中 | 缩减率 | duration_ms | input/output tokens | model_calls | HTTP/gRPC | DB/MCP | 重试 | 扩圈 | 人工分钟 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | --- | --- | ---: | ---: | ---: |
| 4 | 4 | 4 | 6 | 0 | 0.3333 | 1200 | 1000/500 | 4 | 4/0 | 3/3 | 0 | 0 | 0 |

**单接口请求记录**
| 用例 ID | curl 请求 | 请求参数 | 返回数据 | 是否通过 | 不通过原因 |
| --- | --- | --- | --- | --- | --- |
| API-001 | `curl -sS -X POST http://127.0.0.1/api/users -d '{\"name\":\"codex_api_test_user\"}'` | body.name | 201 {id:1,name:codex_api_test_user} | 通过 | 无 |
| BND-001 | `curl -sS -X POST http://127.0.0.1/api/users -d '{}'` | body missing name | 400 missing name | 通过 | 无 |
| SEC-001 | `curl -sS -X POST http://127.0.0.1/api/users -d '{\"name\":\"codex_api_test_user\"}'` | no Authorization | 401 unauthorized | 通过 | 无 |
| API-002 | `curl -sS http://127.0.0.1/api/users/1` | path.id=1 | 200 {id:1,name:codex_api_test_user} | 通过 | 无 |

**断言执行记录**
| 用例ID | 断言ID | 断言类型 | 预期 | 实际 | 结果 | 证据路径 |
| --- | --- | --- | --- | --- | --- | --- |
| API-001 | ASSERT-001 | 状态码 | 201 | 201 | 通过 | 执行记录.md#单接口请求记录 |
| BND-001 | ASSERT-002 | 状态码 | 400 | 400 | 通过 | 执行记录.md#单接口请求记录 |
| SEC-001 | ASSERT-003 | 状态码 | 401 | 401 | 通过 | 执行记录.md#单接口请求记录 |
| API-002 | ASSERT-004 | 状态码 | 200 | 200 | 通过 | 执行记录.md#单接口请求记录 |

**证据包**
| 证据包ID | 用例ID | 请求证据 | 响应断言 | DB断言 | 副作用断言 | 环境证据 | 清理证据 | 证据完整性 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| EVI-001 | API-001 | 执行记录.md#单接口请求记录 | ASSERT-001 | DB-001 | 审计日志不适用 | test | CLEAN-001 | 完整 |
| EVI-002 | BND-001 | 执行记录.md#单接口请求记录 | ASSERT-002 | DB-002 | 无写入 | test | 不适用 | 完整 |
| EVI-003 | SEC-001 | 执行记录.md#单接口请求记录 | ASSERT-003 | DB-003 | 无写入 | test | 不适用 | 完整 |
| EVI-004 | API-002 | 执行记录.md#单接口请求记录 | ASSERT-004 | 不适用 | 不适用 | test | 不适用 | 完整 |

**接口 x 字段语义等价类矩阵执行状态**
| 矩阵单元 ID | 接口 | 字段 | 等价类/取值类别 | 必测级别 | 关联用例 ID | 执行状态 | 证据路径 | 失败/跳过/阻塞原因 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MATRIX-001 | POST /api/users | name | 有效字符串 | 必测 | API-001 | 已执行 | EVI-001 | 无 |
| MATRIX-002 | POST /api/users | name | 缺失 | 必测 | BND-001 | 已执行 | EVI-002 | 无 |
| MATRIX-003 | POST /api/users | token | 缺失 | 必测 | SEC-001 | 已执行 | EVI-003 | 无 |

**场景 x 边界/异常覆盖完整性**
| 覆盖单元 ID | 场景ID | 覆盖类型 | 输入/状态组合 | 边界值或反例 | 必测级别 | 关联用例 ID | 执行状态 | 证据路径 | 失败/跳过/阻塞原因 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SCENE-001 | SCN-001 | 正常 | 合法 name | codex_api_test_user | 必测 | API-001 | 已执行 | EVI-001 | 无 |
| SCENE-002 | SCN-001 | 边界 | 缺失 name | omit name | 必测 | BND-001 | 已执行 | EVI-002 | 无 |
| SCENE-003 | SCN-001 | 权限 | 缺失 token | omit Authorization | 必测 | SEC-001 | 已执行 | EVI-003 | 无 |

**跨接口一致性执行记录**
| 一致性 ID | 逻辑类似接口组 | 字段/业务规则 | 等价类 | 各接口证据路径 | 对比结果 | 是否通过 | 失败/跳过/阻塞原因 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| CONS-001 | POST /api/users, GET /api/users/{id} | name | 有效字符串 | POST: 执行记录.md#单接口请求记录; GET: 执行记录.md#单接口请求记录 | 一致 | 通过 | 无 |

**接口编排链路执行记录**
| 链路 ID | 步骤 | curl 请求 | 提取数据 | 传递到 | 步骤结果 | 失败原因 |
| --- | --- | --- | --- | --- | --- | --- |
| FLOW-001 | 1 | POST /api/users | id=1 | GET path | 通过 | 无 |

**DB 验证记录**
| 验证ID | 用例/链路ID | 查询或写入验证 | 预期结果 | 实际结果 | 结论 |
| --- | --- | --- | --- | --- | --- |
| DB-001 | API-001 | select * from users where name='codex_api_test_user' | 1 行 | 1 行 | 通过 |
| DB-002 | BND-001 | select count(*) from users where request_id='BND-001' | 0 行 | 0 行 | 通过 |
| DB-003 | SEC-001 | select count(*) from users where request_id='SEC-001' | 0 行 | 0 行 | 通过 |
"""


REPORT = """# 测试报告

**测试执行汇总**
| 指标 | 数量 | 说明 |
| --- | --- | --- |
| 计划用例总数 | 4 | planner/reviewer 确认 |
| 已执行用例数 | 4 | 有真实请求 |
| 通过用例数 | 4 | 响应和 DB 均通过 |
| 未通过用例数 | 0 | 无 |
| 跳过用例数 | 0 | 无 |
| 阻塞用例数 | 0 | 无 |
| 未执行用例数 | 0 | 无 |

**编码前测试方案摘要**
| 类别 | 摘要 | 备注 |
| --- | --- | --- |
| 变更代码影响接口清单 | POST /api/users 已覆盖 | API-001 |

**多角色评审摘要**
| 角色 | 结论 | 说明 |
| --- | --- | --- |
| 资深测试工程师 | 通过 | 无阻塞 |
| 资深产品经理 | 通过 | 无阻塞 |
| 资深软件工程师 | 通过 | 无阻塞 |
| 安全工程师 | 通过 | 无阻塞 |
| 测试证据审计员 | 通过 | 无阻塞 |

**证据完整性评估**
| 证据包ID | 用例ID | 证据完整性 | 结论影响 |
| --- | --- | --- | --- |
| EVI-001 | API-001 | 完整 | 不影响 |

**接口 x 字段语义等价类矩阵执行完整性**
| 矩阵单元 ID | 接口 | 字段 | 等价类/取值类别 | 必测级别 | 关联用例 ID | 执行状态 | 证据路径 | 失败/跳过/阻塞原因 | 报告结论影响 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MATRIX-001 | POST /api/users | name | 有效字符串 | 必测 | API-001 | 已执行 | EVI-001 | 无 | 不影响 |

**场景 x 边界/异常覆盖完整性**
| 覆盖单元 ID | 场景ID | 覆盖类型 | 输入/状态组合 | 边界值或反例 | 必测级别 | 关联用例 ID | 执行状态 | 证据路径 | 失败/跳过/阻塞原因 | 报告结论影响 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SCENE-001 | SCN-001 | 正常 | 合法 name | codex_api_test_user | 必测 | API-001 | 已执行 | EVI-001 | 无 | 不影响 |

**覆盖率评估**
| 覆盖维度 | 已覆盖 | 总数 | 覆盖率 | 未覆盖项和原因 |
| --- | --- | --- | --- | --- |
| 需求覆盖率 | 1 | 1 | 100% | 无 |
| 必测有效交互覆盖率 | 3 | 3 | 100% | 无 |
| 必测决策规则覆盖率 | 1 | 1 | 100% | 无 |

**执行效率指标**
| 候选用例 | 选中用例 | 执行用例 | 基线用例 | 无价值选中 | 缩减率 | duration_ms | tokens | 模型/工具调用 | 重试/扩圈 | 人工分钟 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | ---: |
| 4 | 4 | 4 | 6 | 0 | 0.3333 | 1200 | 1500 | 4/10 | 0/0 | 0 |

**覆盖与证据可信度评分**
- 覆盖可信度：90/100
- 证据可信度：90/100
- 综合可信度：90
- 可信度等级：高
- 是否允许作为发布门禁依据：是

**最终总结**
- 最终结论：通过
- 本次需求测试是否通过：通过
- 通过依据：真实请求、断言、DB 验证、证据包完整
- 复验范围：API-001
"""


def write_fixture(
    name: str,
    plan: str = PLAN,
    review: str = REVIEW,
    execution: str = EXECUTION,
    report: str = REPORT,
    impact: dict = IMPACT,
    policy: dict = POLICY,
    evidence: dict = EVIDENCE,
) -> None:
    directory = ROOT / name
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "测试方案.md").write_text(plan, encoding="utf-8")
    (directory / "测试用例评审.md").write_text(review, encoding="utf-8")
    (directory / "执行记录.md").write_text(execution, encoding="utf-8")
    (directory / "测试报告.md").write_text(report, encoding="utf-8")
    (directory / "代码影响分析.json").write_text(json.dumps(impact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (directory / "测试策略.json").write_text(json.dumps(policy, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (directory / "执行证据.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    for child in ROOT.iterdir():
        if child.is_dir() and child.name != "__pycache__":
            shutil.rmtree(child)

    write_fixture("pass_full")
    write_fixture(
        "fail_missing_structured_route_analysis",
        plan=PLAN.replace("**结构化路由影响分析**", "**缺失结构化分析**", 1),
    )
    structured_plan = PLAN.replace(
        "| 结构化路由分析工具优先 | 当前项目未提供可用结构化路由分析工具 | 否 | 不适用 | 中 | 代码 diff + 路由定义 + API 文档 + Agent 推理 |",
        "| 结构化路由分析工具优先 | 项目可用结构化路由分析工具 | 是 | 代码影响分析.json | 高 | 不适用 |",
    )
    structured_impact = deepcopy(IMPACT)
    structured_impact.update(
        {
            "analysis_commit": "fixture-structured-route",
            "analysis_sources": ["结构化路由分析工具"],
            "direct_routes": [{"method": "POST", "path": "/api/users"}],
            "indirect_routes": [{"method": "GET", "path": "/api/users/{id}"}],
            "similar_routes": [],
        }
    )
    structured_impact["analysis_baseline"]["head_commit"] = "fixture-structured-route"
    write_fixture("pass_structured_route_analysis", plan=structured_plan, impact=structured_impact)
    missing_route_impact = dict(structured_impact)
    missing_route_impact.update(
        {
            "direct_routes": [{"method": "DELETE", "path": "/api/users/{id}"}],
            "indirect_routes": [],
        }
    )
    write_fixture("fail_structured_route_not_in_impact", plan=structured_plan, impact=missing_route_impact)
    write_fixture("fail_missing_change_impact_list", plan=PLAN.replace("**变更代码影响接口清单**", "**缺失清单**", 1))
    write_fixture("fail_missing_role_review", review=REVIEW.replace("| 测试证据审计员 | 证据/断言 | 通过 | 无 | 无 | 无 | 记录证据包 |\n", ""))
    write_fixture("fail_required_matrix_skipped", execution=EXECUTION.replace("| MATRIX-001 | POST /api/users | name | 有效字符串 | 必测 | API-001 | 已执行 | EVI-001 | 无 |", "| MATRIX-001 | POST /api/users | name | 有效字符串 | 必测 | API-001 | 跳过 |  | 未执行 |"))
    write_fixture("fail_only_http_200_no_assertions", execution=EXECUTION.replace("**断言执行记录**", "**断言执行记录**\n| 用例ID | 断言ID | 断言类型 | 预期 | 实际 | 结果 | 证据路径 |\n| --- | --- | --- | --- | --- | --- | --- |\n", 1).replace("| API-001 | ASSERT-001 | 状态码 | 201 | 201 | 通过 | 执行记录.md#单接口请求记录 |\n", ""), report=REPORT.replace("- 通过依据：真实请求、断言、DB 验证、证据包完整", "- 通过依据：仅 HTTP 200"))
    write_fixture("fail_no_db_for_write_api", execution=EXECUTION.replace("| DB-001 | API-001 | select * from users where name='codex_api_test_user' | 1 行 | 1 行 | 通过 |", "| 无 | 无 | 无 | 无 | 无 | 无 |"))
    write_fixture(
        "fail_no_db_for_implicit_post",
        execution=EXECUTION
        .replace("-X POST ", "")
        .replace("| DB-001 | API-001 | select * from users where name='codex_api_test_user' | 1 行 | 1 行 | 通过 |", "| 无 | 无 | 无 | 无 | 无 | 无 |"),
    )
    write_fixture(
        "fail_cross_interface_missing_independent_evidence",
        execution=EXECUTION.replace(
            "POST: 执行记录.md#单接口请求记录; GET: 执行记录.md#单接口请求记录",
            "POST: 执行记录.md#单接口请求记录",
        ),
    )
    non_pass_report = REPORT.replace("- 最终结论：通过", "- 最终结论：失败").replace("- 本次需求测试是否通过：通过", "- 本次需求测试是否通过：失败")
    write_fixture("fail_non_pass_without_closure_plan", report=non_pass_report)


if __name__ == "__main__":
    main()
