"""
Swarm Intelligence Pipeline — orchestrates all 20 parts end-to-end.

Parts 16-19 integrations are lightweight descriptors returned in the result;
full DB wiring happens in the router.

Part 16 — Marketplace: swarms are publishable as products
Part 17 — Studio: visual canvas descriptors
Part 18 — Observability: analytics payloads
Part 19 — Copilot: intent → swarm formation
"""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from typing import Optional

from src.services.swarm.formation_engine import (
    SwarmFormationEngine, LeadershipEngine, TaskDecompositionEngine,
    SwarmBlueprint, LeadershipDecision, DecomposedTask,
)
from src.services.swarm.intelligence_engine import (
    CollectiveMemory, ObservationEngine, DebateEngine, VotingEngine,
    ConsensusEngine, PredictionEngine, ReputationEngine, SwarmLearningEngine,
    Observation, Argument, Vote, Prediction,
    ObservationSummary, DebateResult, VoteTally, ConsensusResult,
)
from src.services.swarm.simulation_engine import (
    SimulationEngine, ExecutionCoordinator, SwarmSimulation, ExecutionPlan,
)


@dataclass
class SwarmSessionResult:
    session_id: str
    swarm_id: str
    trigger: str

    # Phase outputs
    blueprint: Optional[SwarmBlueprint]
    observation_summary: ObservationSummary
    debate_result: DebateResult
    vote_tally: VoteTally
    consensus: ConsensusResult
    leader: LeadershipDecision

    # Tasks
    tasks: list[DecomposedTask]
    execution_plan: Optional[ExecutionPlan]

    # Simulation
    simulation: Optional[SwarmSimulation]

    # Intelligence
    learned_patterns: list
    learning_record: dict

    # Integrations (Parts 16-19)
    marketplace_descriptor: dict
    studio_nodes: dict
    observability_payload: dict

    # Metadata
    processing_ms: float
    phase_timings: dict


@dataclass
class FormSwarmResult:
    blueprint: SwarmBlueprint
    tasks: list[DecomposedTask]
    simulation: SwarmSimulation
    execution_plan: ExecutionPlan
    learned_patterns: list
    enterprise_config: Optional[dict]
    studio_nodes: dict
    processing_ms: float


class SwarmPipeline:
    """
    End-to-end swarm pipeline. Two main entry points:
    1. form() — create a swarm from a goal
    2. run_session() — run observe→debate→vote→consensus on a trigger
    """

    def __init__(self):
        self._formation = SwarmFormationEngine()
        self._leadership = LeadershipEngine()
        self._decompose = TaskDecompositionEngine()
        self._memory_store: dict[str, CollectiveMemory] = {}
        self._obs_engine = ObservationEngine()
        self._debate_engine = DebateEngine()
        self._voting_engine = VotingEngine()
        self._consensus_engine = ConsensusEngine()
        self._prediction_engine = PredictionEngine()
        self._reputation_engine = ReputationEngine()
        self._learning_engine = SwarmLearningEngine()
        self._simulation_engine = SimulationEngine()
        self._coordinator = ExecutionCoordinator()

    # ── Part 2 + 13 + 15: Form a swarm ───────────────────────────────────────
    def form(
        self,
        goal: str,
        name: str = "",
        org_id: Optional[str] = None,
        department: Optional[str] = None,
    ) -> FormSwarmResult:
        t0 = time.monotonic()

        blueprint = self._formation.form(goal, name)
        tasks = self._decompose.decompose(goal, blueprint.domain)
        learned_patterns = self._learning_engine.find_relevant_patterns(
            blueprint.domain, len(blueprint.roles)
        )

        # Simulation with mock member dicts from blueprint
        mock_members = [
            {"id": str(uuid.uuid4()), "agent_name": r.agent_name, "role": r.role,
             "reputation_score": 0.65, "status": "idle"}
            for r in blueprint.roles
        ]
        simulation = self._simulation_engine.simulate(
            swarm_name=blueprint.name, domain=blueprint.domain,
            members=mock_members,
            tasks=[{"title": t.title, "estimated_ms": t.estimated_ms,
                    "preferred_role": t.preferred_role,
                    "depends_on_indices": t.depends_on_indices}
                   for t in tasks],
            consensus_threshold=blueprint.consensus_threshold,
            voting_strategy=blueprint.voting_strategy,
        )

        mock_tasks = [{"id": str(uuid.uuid4()), "title": t.title,
                       "preferred_role": t.preferred_role,
                       "depends_on_indices": t.depends_on_indices,
                       "estimated_ms": t.estimated_ms} for t in tasks]
        execution_plan = self._coordinator.build_plan("new", mock_tasks, mock_members)

        enterprise_config = None
        if org_id and department:
            from src.services.swarm.formation_engine import EnterpriseSwarmManager
            mgr = EnterpriseSwarmManager()
            cfg = mgr.configure(org_id, department)
            enterprise_config = cfg.__dict__

        studio_nodes = _build_studio_nodes(blueprint)
        ms = (time.monotonic() - t0) * 1000

        return FormSwarmResult(
            blueprint=blueprint, tasks=tasks, simulation=simulation,
            execution_plan=execution_plan, learned_patterns=learned_patterns,
            enterprise_config=enterprise_config,
            studio_nodes=studio_nodes,
            processing_ms=round(ms, 1),
        )

    # ── Parts 4-11: Run a decision session ────────────────────────────────────
    def run_session(
        self,
        swarm_id: str,
        trigger: str,
        member_observations: list[dict],  # [{member_id, agent_name, content, obs_type, confidence}]
        member_votes: list[dict],         # [{member_id, agent_name, vote, weight, confidence, rationale}]
        member_predictions: list[dict],   # [{member_id, agent_name, claim, probability, confidence}]
        members: list[dict],
        consensus_threshold: float = 0.67,
        voting_strategy: str = "weighted",
        blueprint: Optional[SwarmBlueprint] = None,
    ) -> SwarmSessionResult:
        t0 = time.monotonic()
        timings: dict[str, float] = {}
        session_id = str(uuid.uuid4())

        # Collective memory for this session
        memory = self._memory_store.setdefault(swarm_id, CollectiveMemory(swarm_id))

        # ── Observe ───────────────────────────────────────────────────────────
        t1 = time.monotonic()
        observations = [
            Observation(
                member_id=o["member_id"], agent_name=o["agent_name"],
                content=o["content"], obs_type=o.get("obs_type", "fact"),
                confidence=o.get("confidence", 0.5),
                evidence=o.get("evidence", []),
            )
            for o in member_observations
        ]
        for obs in observations:
            adj_conf = self._obs_engine.validate(obs, observations)
            memory.add_fact(type("F", (), {
                "key": obs.content[:40], "value": obs.content,
                "source_agent": obs.agent_name, "confidence": adj_conf,
                "fact_type": obs.obs_type, "tags": [],
            })())
        obs_summary = self._obs_engine.summarize(observations)
        timings["observe_ms"] = (time.monotonic() - t1) * 1000

        # ── Debate (auto-generated from observations) ─────────────────────────
        t2 = time.monotonic()
        arguments = _generate_debate_from_observations(observations, session_id)
        debate_result = self._debate_engine.analyze(arguments)
        timings["debate_ms"] = (time.monotonic() - t2) * 1000

        # ── Vote ──────────────────────────────────────────────────────────────
        t3 = time.monotonic()
        votes = [
            Vote(
                member_id=v["member_id"], agent_name=v["agent_name"],
                vote=v["vote"], weight=v.get("weight", 1.0),
                confidence=v.get("confidence", 0.5),
                rationale=v.get("rationale", ""),
            )
            for v in member_votes
        ]
        tally = self._voting_engine.tally(votes, voting_strategy)
        timings["vote_ms"] = (time.monotonic() - t3) * 1000

        # ── Consensus ─────────────────────────────────────────────────────────
        t4 = time.monotonic()
        consensus = self._consensus_engine.reach_consensus(
            tally, consensus_threshold, debate_result, trigger
        )
        memory.add_decision(consensus.final_decision)
        timings["consensus_ms"] = (time.monotonic() - t4) * 1000

        # ── Leadership ────────────────────────────────────────────────────────
        leader = self._leadership.select_leader(trigger, members)

        # ── Predictions ───────────────────────────────────────────────────────
        predictions = [
            Prediction(
                member_id=p["member_id"], agent_name=p["agent_name"],
                claim=p["claim"], probability=p["probability"],
                confidence=p.get("confidence", 0.6),
                time_horizon=p.get("time_horizon", "1d"),
                domain=p.get("domain", "general"),
            )
            for p in member_predictions
        ]
        aggregated_pred = self._prediction_engine.aggregate_predictions(predictions) if predictions else {}

        # ── Tasks ─────────────────────────────────────────────────────────────
        domain = blueprint.domain if blueprint else "general"
        tasks = self._decompose.decompose(trigger, domain)

        task_dicts = [{"id": str(uuid.uuid4()), "title": t.title,
                       "preferred_role": t.preferred_role,
                       "depends_on_indices": t.depends_on_indices,
                       "estimated_ms": t.estimated_ms} for t in tasks]
        execution_plan = self._coordinator.build_plan(swarm_id, task_dicts, members)

        # ── Learning ──────────────────────────────────────────────────────────
        patterns = self._learning_engine.find_relevant_patterns(domain, len(members))
        learning_record = self._learning_engine.build_learning_record(
            swarm_id=swarm_id, domain=domain,
            team_roles=[m.get("role", "executor") for m in members],
            consensus_reached=consensus.outcome == "approved",
            processing_ms=(time.monotonic() - t0) * 1000,
        )

        processing_ms = (time.monotonic() - t0) * 1000

        # ── Integration payloads (Parts 16-19) ────────────────────────────────
        marketplace_descriptor = _build_marketplace_descriptor(
            blueprint, consensus, len(members)
        )
        studio_nodes = _build_studio_nodes(blueprint) if blueprint else {}
        observability_payload = _build_observability_payload(
            session_id=session_id, swarm_id=swarm_id, trigger=trigger,
            obs_summary=obs_summary, tally=tally, consensus=consensus,
            predictions=predictions, aggregated_pred=aggregated_pred,
            processing_ms=processing_ms,
        )

        return SwarmSessionResult(
            session_id=session_id, swarm_id=swarm_id, trigger=trigger,
            blueprint=blueprint,
            observation_summary=obs_summary,
            debate_result=debate_result,
            vote_tally=tally,
            consensus=consensus,
            leader=leader,
            tasks=tasks,
            execution_plan=execution_plan,
            simulation=None,
            learned_patterns=patterns,
            learning_record=learning_record,
            marketplace_descriptor=marketplace_descriptor,
            studio_nodes=studio_nodes,
            observability_payload=observability_payload,
            processing_ms=round(processing_ms, 1),
            phase_timings=timings,
        )


# ── Integration helpers ───────────────────────────────────────────────────────

def _generate_debate_from_observations(
    observations: list[Observation], session_id: str
) -> list[Argument]:
    """Auto-synthesise a debate from observations (proposal + counters from risks)."""
    args: list[Argument] = []
    proposals = [o for o in observations if o.obs_type in ("opportunity", "signal", "fact")]
    risks = [o for o in observations if o.obs_type == "risk"]

    for i, obs in enumerate(proposals[:3]):
        arg_id = str(uuid.uuid4())
        args.append(Argument(
            id=arg_id, member_id=obs.member_id, agent_name=obs.agent_name,
            arg_type="proposal" if i == 0 else "support",
            content=obs.content, targets_id=None if i == 0 else (args[0].id if args else None),
            confidence=obs.confidence, evidence_score=len(obs.evidence) * 0.2,
            round_number=1,
        ))

    for obs in risks[:2]:
        args.append(Argument(
            id=str(uuid.uuid4()), member_id=obs.member_id, agent_name=obs.agent_name,
            arg_type="counter",
            content=obs.content, targets_id=args[0].id if args else None,
            confidence=obs.confidence, evidence_score=len(obs.evidence) * 0.2,
            round_number=1,
        ))

    return args


def _build_studio_nodes(blueprint: Optional[SwarmBlueprint]) -> dict:
    if not blueprint:
        return {}
    nodes = [{"id": f"swarm_{i}", "type": "swarm_member",
              "data": {"label": r.agent_name, "role": r.role,
                       "weight": r.voting_weight, "capabilities": r.capabilities},
              "position": {"x": 200 * i, "y": 0}}
             for i, r in enumerate(blueprint.roles)]
    edges = [{"id": f"e_{i}_{i+1}", "source": f"swarm_{i}", "target": f"swarm_{i+1}",
               "label": "→"}
             for i in range(len(blueprint.roles) - 1)]
    return {"nodes": nodes, "edges": edges, "swarm_name": blueprint.name}


def _build_marketplace_descriptor(
    blueprint: Optional[SwarmBlueprint],
    consensus: ConsensusResult,
    member_count: int,
) -> dict:
    if not blueprint:
        return {}
    return {
        "type": "swarm",
        "name": blueprint.name,
        "domain": blueprint.domain,
        "agent_count": member_count,
        "tags": blueprint.tags,
        "publishable": True,
        "pricing_suggestion": "monthly",
        "estimated_price_usd": max(19.0, member_count * 5.0),
        "consensus_accuracy": consensus.confidence,
    }


def _build_observability_payload(
    session_id: str, swarm_id: str, trigger: str,
    obs_summary: ObservationSummary, tally: VoteTally,
    consensus: ConsensusResult, predictions: list[Prediction],
    aggregated_pred: dict, processing_ms: float,
) -> dict:
    return {
        "session_id": session_id,
        "swarm_id": swarm_id,
        "trigger": trigger[:100],
        "metrics": {
            "observations": obs_summary.total,
            "avg_observation_confidence": obs_summary.avg_confidence,
            "votes_cast": tally.total_votes,
            "weighted_approve": tally.weighted_approve,
            "consensus_outcome": consensus.outcome,
            "consensus_confidence": consensus.confidence,
            "predictions_made": len(predictions),
            "swarm_probability": aggregated_pred.get("swarm_probability"),
            "processing_ms": processing_ms,
        },
        "risks": obs_summary.risks_identified[:3] if obs_summary.risks_identified else [],
        "consensus_rationale": consensus.rationale[:300],
    }


# ── Part 19: Copilot swarm planner ────────────────────────────────────────────

def plan_swarm_from_intent(intent: str) -> dict:
    """Part 19: Maps user intent → full swarm formation preview."""
    pipeline = SwarmPipeline()
    result = pipeline.form(goal=intent)
    bp = result.blueprint
    sim = result.simulation
    return {
        "swarm_name": bp.name,
        "domain": bp.domain,
        "goal": bp.goal,
        "members": [
            {"role": r.role, "name": r.agent_name,
             "capabilities": r.capabilities, "voting_weight": r.voting_weight}
            for r in bp.roles
        ],
        "consensus_threshold": bp.consensus_threshold,
        "voting_strategy": bp.voting_strategy,
        "simulation": {
            "consensus_probability": sim.consensus_probability,
            "estimated_latency_ms": sim.estimated_latency_ms,
            "estimated_cost_usd": sim.estimated_cost_usd,
            "predicted_accuracy": sim.predicted_accuracy,
        },
        "tasks": [
            {"title": t.title, "role": t.preferred_role, "order": t.order_index}
            for t in result.tasks
        ],
        "explanation": bp.rationale,
        "optimization_suggestions": sim.optimization_suggestions,
    }
