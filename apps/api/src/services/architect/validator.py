"""
Engine 8: Architecture Validator

Rule-based validation. Detects bad designs BEFORE deployment.
Each rule is traceable, deterministic, and has a concrete suggestion.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .architecture_generator import ArchitectureBlueprint
from .registries import CAPABILITY_REGISTRY, MODEL_REGISTRY, TOOL_REGISTRY


@dataclass
class ValidationFinding:
    rule_id: str
    severity: str          # error | warning | info
    category: str
    message: str
    suggestion: str
    affected_component: str


@dataclass
class ValidationResult:
    findings: list[ValidationFinding]
    error_count: int
    warning_count: int
    info_count: int
    passed: bool           # True if no errors
    pass_rate: float       # 0-1 (warnings don't fail)


class ArchitectureValidator:
    """
    Runs all validation rules against a blueprint.
    Produces findings with severity, category, and suggestions.
    """

    def validate(self, blueprint: ArchitectureBlueprint) -> ValidationResult:
        findings: list[ValidationFinding] = []
        findings.extend(self._check_cost(blueprint))
        findings.extend(self._check_security(blueprint))
        findings.extend(self._check_reliability(blueprint))
        findings.extend(self._check_performance(blueprint))
        findings.extend(self._check_architecture(blueprint))

        errors = sum(1 for f in findings if f.severity == "error")
        warnings = sum(1 for f in findings if f.severity == "warning")
        infos = sum(1 for f in findings if f.severity == "info")
        total_rules = 12
        passed_rules = total_rules - errors - warnings

        return ValidationResult(
            findings=findings,
            error_count=errors,
            warning_count=warnings,
            info_count=infos,
            passed=errors == 0,
            pass_rate=round(max(passed_rules / total_rules, 0), 2),
        )

    # ── Cost checks ───────────────────────────────────────────────────────────

    def _check_cost(self, bp: ArchitectureBlueprint) -> list[ValidationFinding]:
        findings = []

        # Check: expensive model used for all roles
        expensive_models = [
            a for a in bp.model_assignments
            if MODEL_REGISTRY.get(a["primary_model"]) and
               MODEL_REGISTRY[a["primary_model"]].cost_per_1m_input >= 5.0
        ]
        all_expensive = len(expensive_models) == len(bp.model_assignments) and len(bp.model_assignments) > 1
        if all_expensive:
            findings.append(ValidationFinding(
                rule_id="COST_001", severity="warning", category="cost",
                message=f"All {len(expensive_models)} agent roles use expensive models (≥$5/M tokens)",
                suggestion="Use gpt-4o-mini or claude-haiku for classification, routing, and simple tasks",
                affected_component="model_assignments",
            ))

        # Check: no local model
        has_local = any(
            MODEL_REGISTRY.get(a["primary_model"]) and MODEL_REGISTRY[a["primary_model"]].local
            for a in bp.model_assignments
        )
        if not has_local:
            findings.append(ValidationFinding(
                rule_id="COST_002", severity="info", category="cost",
                message="No local/offline model option configured",
                suggestion="Add gemma3:4b (Ollama) as fallback for zero-cost offline execution",
                affected_component="model_assignments",
            ))

        # Check: estimated cost too high
        monthly_est = bp.cost_estimate.get("estimated_monthly_at_10k_requests", 0)
        if monthly_est > 500:
            findings.append(ValidationFinding(
                rule_id="COST_003", severity="warning", category="cost",
                message=f"Estimated monthly cost at 10k requests: ${monthly_est:.0f} — potentially high",
                suggestion="Review model assignments and replace expensive models where quality allows",
                affected_component="cost_estimate",
            ))

        return findings

    # ── Security checks ───────────────────────────────────────────────────────

    def _check_security(self, bp: ArchitectureBlueprint) -> list[ValidationFinding]:
        findings = []

        # Healthcare must have audit trail
        if bp.domain == "healthcare":
            has_audit = any(m.get("name") == "decision_memory" for m in bp.memory_architecture)
            if not has_audit:
                findings.append(ValidationFinding(
                    rule_id="SEC_001", severity="error", category="security",
                    message="Healthcare system missing decision audit trail (HIPAA compliance risk)",
                    suggestion="Add decision_memory to store all agent decisions with timestamps and reasoning",
                    affected_component="memory_architecture",
                ))

        # Finance/trading: decision audit
        if bp.domain in ("trading", "finance", "legal"):
            has_decision = any(m.get("name") == "decision_memory" for m in bp.memory_architecture)
            if not has_decision:
                findings.append(ValidationFinding(
                    rule_id="SEC_002", severity="warning", category="security",
                    message=f"{bp.domain.title()} system missing decision audit trail",
                    suggestion="Add decision_memory for regulatory compliance and audit logging",
                    affected_component="memory_architecture",
                ))

        # High-stakes workflows need human approval
        is_high_stakes = bp.domain in ("trading", "healthcare", "legal", "finance")
        has_irreversible = any(
            w.get("name") in ("trading_signal", "code_review_pipeline") or
            any(s.get("type") == "action" for s in w.get("steps", []))
            for w in bp.workflows
        )
        if is_high_stakes and has_irreversible and not bp.scale_estimate.get("horizontal_scale_ready"):
            wf_has_approval = any(w.get("has_human_approval") for w in bp.workflows)
            if not wf_has_approval:
                findings.append(ValidationFinding(
                    rule_id="SEC_003", severity="warning", category="security",
                    message=f"High-stakes {bp.domain} workflow executes actions without human approval",
                    suggestion="Add human_approval node before executing irreversible actions (trades, prescriptions, contracts)",
                    affected_component="workflows",
                ))

        return findings

    # ── Reliability checks ────────────────────────────────────────────────────

    def _check_reliability(self, bp: ArchitectureBlueprint) -> list[ValidationFinding]:
        findings = []

        # Check: workflow retry
        no_retry_workflows = [w for w in bp.workflows if not w.get("has_retry", True)]
        if no_retry_workflows:
            findings.append(ValidationFinding(
                rule_id="REL_001", severity="warning", category="reliability",
                message=f"{len(no_retry_workflows)} workflow(s) have no retry policy",
                suggestion="Enable retry with exponential backoff for all external API calls",
                affected_component="workflows",
            ))

        # Check: fallback model
        no_fallback = [a for a in bp.model_assignments if not a.get("fallback_model")]
        if no_fallback:
            findings.append(ValidationFinding(
                rule_id="REL_002", severity="warning", category="reliability",
                message=f"{len(no_fallback)} agent(s) have no fallback model",
                suggestion="Specify a fallback model (gpt-4o-mini) to handle primary model failures",
                affected_component="model_assignments",
            ))

        # Check: notifications for failures
        has_notifications = "notifications" in bp.capabilities
        if not has_notifications and bp.complexity_score > 0.4:
            findings.append(ValidationFinding(
                rule_id="REL_003", severity="info", category="reliability",
                message="No failure notification channel configured for a complex system",
                suggestion="Add notifications capability to alert on agent failures via Slack or email",
                affected_component="capabilities",
            ))

        return findings

    # ── Performance checks ────────────────────────────────────────────────────

    def _check_performance(self, bp: ArchitectureBlueprint) -> list[ValidationFinding]:
        findings = []

        # Check: all sequential workflows
        for wf in bp.workflows:
            steps = wf.get("steps", [])
            parallel_steps = sum(1 for s in steps if s.get("parallel"))
            if len(steps) > 4 and parallel_steps == 0:
                findings.append(ValidationFinding(
                    rule_id="PERF_001", severity="info", category="performance",
                    message=f"Workflow '{wf.get('name')}' has {len(steps)} sequential steps — no parallelism",
                    suggestion="Mark independent steps (e.g., parallel data fetches) as parallel=True",
                    affected_component=f"workflows.{wf.get('name')}",
                ))
                break

        # Check: slow models for real-time tasks
        slow_models = [a for a in bp.model_assignments
                       if MODEL_REGISTRY.get(a["primary_model"]) and
                          MODEL_REGISTRY[a["primary_model"]].latency_tier == "slow"]
        if slow_models:
            findings.append(ValidationFinding(
                rule_id="PERF_002", severity="info", category="performance",
                message=f"Slow model ({slow_models[0]['primary_model']}) used — expect high latency (10-30s)",
                suggestion="Use gpt-4o-mini or claude-haiku for latency-sensitive tasks",
                affected_component="model_assignments",
            ))

        return findings

    # ── Architecture checks ───────────────────────────────────────────────────

    def _check_architecture(self, bp: ArchitectureBlueprint) -> list[ValidationFinding]:
        findings = []

        # Check: no memory for stateful agent
        has_memory = len(bp.memory_architecture) > 0
        if not has_memory:
            findings.append(ValidationFinding(
                rule_id="ARCH_001", severity="warning", category="architecture",
                message="No memory system configured — agents cannot persist state or learn",
                suggestion="Add at least workspace_memory for task and context persistence",
                affected_component="memory_architecture",
            ))

        # Check: too many tools per agent
        for agent in bp.agents:
            if len(agent.get("tools", [])) > 6:
                findings.append(ValidationFinding(
                    rule_id="ARCH_002", severity="info", category="architecture",
                    message=f"Agent '{agent['name']}' has {len(agent['tools'])} tools — may reduce focus",
                    suggestion="Consider splitting into 2 specialised agents (e.g., data-agent + action-agent)",
                    affected_component=f"agents.{agent['name']}",
                ))
                break

        # Check: capability has no tool
        for cap in bp.capabilities:
            cap_entry = CAPABILITY_REGISTRY.get(cap)
            if cap_entry and cap_entry.required_tools:
                tool_found = any(
                    t.get("capability") == cap
                    for t in bp.tools
                )
                if not tool_found:
                    findings.append(ValidationFinding(
                        rule_id="ARCH_003", severity="warning", category="architecture",
                        message=f"Capability '{cap}' requires tools but none assigned",
                        suggestion=f"Add one of: {', '.join(cap_entry.required_tools[:3])}",
                        affected_component=f"capabilities.{cap}",
                    ))

        return findings
