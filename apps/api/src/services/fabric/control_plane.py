"""
Parts 1-7, 22-23: Global Runtime Fabric — Control Plane & Data Plane.

Part 1  — AuraFabric (fabric orchestrator: deploy, schedule, route, scale, recover)
Part 2  — KubernetesRuntime (cluster/node/deployment/service management)
Part 3  — MultiClusterArchitecture (cluster discovery, registration, health)
Part 4  — GlobalAgentScheduler (latency/cost/compliance/capacity/region scheduling)
Part 5  — EdgeExecution (lightweight edge agents close to users)
Part 6  — GlobalLoadBalancer (cluster/region/deployment routing decisions)
Part 7  — ServiceMesh (mTLS, discovery, retries, traffic splitting, circuit breaking)
Part 22 — FabricControlPlane (scheduling, policies, discovery, governance)
Part 23 — FabricDataPlane (execution, routing, communication)
"""
from __future__ import annotations

import hashlib
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional


# ═══════════════════════════════════════════════════════════════════════════════
# PART 3: GLOBAL REGIONS + CLUSTERS CATALOGUE
# ═══════════════════════════════════════════════════════════════════════════════

GLOBAL_REGIONS: list[dict] = [
    {"name": "us-east-1",      "display": "US East (Virginia)",    "geography": "us-east",     "primary": True,  "gpu": True,  "edge": True,  "cost": 1.0,  "latency_ms": 10},
    {"name": "us-west-2",      "display": "US West (Oregon)",      "geography": "us-west",     "primary": False, "gpu": True,  "edge": True,  "cost": 1.05, "latency_ms": 12},
    {"name": "eu-west-1",      "display": "Europe (Ireland)",      "geography": "europe",      "primary": False, "gpu": True,  "edge": True,  "cost": 1.15, "latency_ms": 25},
    {"name": "eu-central-1",   "display": "Europe (Frankfurt)",    "geography": "europe",      "primary": False, "gpu": False, "edge": True,  "cost": 1.20, "latency_ms": 20},
    {"name": "ap-southeast-1", "display": "Asia (Singapore)",      "geography": "asia-pacific","primary": False, "gpu": True,  "edge": True,  "cost": 1.25, "latency_ms": 80},
    {"name": "ap-northeast-1", "display": "Asia (Tokyo)",          "geography": "asia-pacific","primary": False, "gpu": False, "edge": False, "cost": 1.30, "latency_ms": 90},
    {"name": "me-south-1",     "display": "Middle East (Bahrain)", "geography": "middle-east", "primary": False, "gpu": False, "edge": False, "cost": 1.40, "latency_ms": 60},
    {"name": "ap-south-1",     "display": "India (Mumbai)",        "geography": "india",       "primary": False, "gpu": False, "edge": True,  "cost": 0.95, "latency_ms": 50},
]

COMPLIANCE_REGIONS: dict[str, list[str]] = {
    "gdpr":  ["eu-west-1", "eu-central-1"],
    "hipaa": ["us-east-1", "us-west-2"],
    "soc2":  ["us-east-1", "us-west-2", "eu-west-1"],
    "india": ["ap-south-1"],
}


# ═══════════════════════════════════════════════════════════════════════════════
# PART 2: KUBERNETES RUNTIME
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class K8sDeploymentSpec:
    name: str
    namespace: str
    image: str
    tag: str
    replicas: int
    cpu_request: str      # "500m"
    cpu_limit: str        # "2000m"
    memory_request: str   # "512Mi"
    memory_limit: str     # "2Gi"
    env_vars: dict
    secrets: list[str]
    labels: dict
    workload_type: str    # deployment | statefulset | job | cronjob
    strategy: str         # rolling | recreate
    health_check_path: str = "/health"
    gpu_count: int = 0
    node_selector: dict = field(default_factory=dict)


@dataclass
class K8sManifest:
    """Generated Kubernetes YAML manifest (cloud-agnostic)."""
    kind: str
    name: str
    namespace: str
    yaml_content: str
    api_version: str = "apps/v1"


class KubernetesRuntime:
    """
    Part 2: Kubernetes-native runtime.
    Generates k8s manifests + manages deployments/statefulsets/jobs/services/ingress.
    Cloud-agnostic: works with any k8s cluster (EKS, GKE, AKS, self-hosted).
    """

    def generate_deployment_manifest(self, spec: K8sDeploymentSpec) -> K8sManifest:
        strategy_yaml = (
            """  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0"""
            if spec.strategy == "rolling" else
            "  strategy:\n    type: Recreate"
        )

        env_yaml = "\n".join([
            f"          - name: {k}\n            value: \"{v}\""
            for k, v in spec.env_vars.items()
        ]) if spec.env_vars else ""

        secret_yaml = "\n".join([
            f"          - name: {s}\n            valueFrom:\n              secretKeyRef:\n                name: {s.lower()}\n                key: value"
            for s in spec.secrets
        ]) if spec.secrets else ""

        gpu_yaml = f"\n          resources:\n            limits:\n              nvidia.com/gpu: {spec.gpu_count}" if spec.gpu_count > 0 else ""

        node_selector_yaml = ""
        if spec.node_selector:
            node_selector_yaml = "      nodeSelector:\n" + "\n".join(
                f"        {k}: \"{v}\"" for k, v in spec.node_selector.items()
            )
        if spec.gpu_count > 0:
            node_selector_yaml += "\n      nodeSelector:\n        accelerator: nvidia-tesla-a100"

        yaml = f"""apiVersion: apps/v1
kind: Deployment
metadata:
  name: {spec.name}
  namespace: {spec.namespace}
  labels:
    app: {spec.name}
    managed-by: aura-fabric
{self._labels_yaml(spec.labels, indent=4)}
spec:
  replicas: {spec.replicas}
{strategy_yaml}
  selector:
    matchLabels:
      app: {spec.name}
  template:
    metadata:
      labels:
        app: {spec.name}
    spec:
{node_selector_yaml}
      containers:
        - name: {spec.name}
          image: {spec.image}:{spec.tag}
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: {spec.cpu_request}
              memory: {spec.memory_request}
            limits:
              cpu: {spec.cpu_limit}
              memory: {spec.memory_limit}{gpu_yaml}
          env:
{env_yaml}
{secret_yaml}
          livenessProbe:
            httpGet:
              path: {spec.health_check_path}
              port: 8080
            initialDelaySeconds: 30
            periodSeconds: 10
          readinessProbe:
            httpGet:
              path: {spec.health_check_path}
              port: 8080
            initialDelaySeconds: 10
            periodSeconds: 5
"""
        return K8sManifest(kind="Deployment", name=spec.name,
                           namespace=spec.namespace, yaml_content=yaml)

    def generate_hpa_manifest(self, name: str, namespace: str,
                               min_r: int, max_r: int, target_cpu: int) -> K8sManifest:
        yaml = f"""apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: {name}-hpa
  namespace: {namespace}
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: {name}
  minReplicas: {min_r}
  maxReplicas: {max_r}
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: {target_cpu}
    - type: Resource
      resource:
        name: memory
        target:
          type: Utilization
          averageUtilization: 80
"""
        return K8sManifest(kind="HorizontalPodAutoscaler", name=f"{name}-hpa",
                           namespace=namespace, yaml_content=yaml, api_version="autoscaling/v2")

    def generate_service_manifest(self, name: str, namespace: str,
                                   port: int = 8080) -> K8sManifest:
        yaml = f"""apiVersion: v1
kind: Service
metadata:
  name: {name}
  namespace: {namespace}
  labels:
    app: {name}
    managed-by: aura-fabric
spec:
  selector:
    app: {name}
  ports:
    - protocol: TCP
      port: 80
      targetPort: {port}
  type: ClusterIP
"""
        return K8sManifest(kind="Service", name=name, namespace=namespace,
                           yaml_content=yaml, api_version="v1")

    def generate_network_policy(self, name: str, namespace: str,
                                 allowed_namespaces: list[str]) -> K8sManifest:
        """Part 17: Tenant network isolation via Kubernetes NetworkPolicy."""
        ns_selectors = "\n".join([
            f"      - namespaceSelector:\n          matchLabels:\n            kubernetes.io/metadata.name: {ns}"
            for ns in allowed_namespaces
        ])
        yaml = f"""apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: {name}-netpol
  namespace: {namespace}
spec:
  podSelector:
    matchLabels:
      app: {name}
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
{ns_selectors}
  egress:
    - to:
{ns_selectors}
    - to:
      - namespaceSelector:
          matchLabels:
            kubernetes.io/metadata.name: kube-system
"""
        return K8sManifest(kind="NetworkPolicy", name=f"{name}-netpol",
                           namespace=namespace, yaml_content=yaml, api_version="networking.k8s.io/v1")

    def _labels_yaml(self, labels: dict, indent: int = 2) -> str:
        if not labels: return ""
        pad = " " * indent
        return "\n".join(f"{pad}{k}: {v}" for k, v in labels.items())


# ═══════════════════════════════════════════════════════════════════════════════
# PART 4: GLOBAL AGENT SCHEDULER
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class SchedulingConstraints:
    required_region: Optional[str] = None
    required_geography: Optional[str] = None
    compliance_requirement: Optional[str] = None  # gdpr | hipaa | soc2 | india
    max_cost_multiplier: float = 2.0
    prefer_edge: bool = False
    require_gpu: bool = False
    org_id: Optional[str] = None


@dataclass
class ClusterCandidate:
    cluster_id: str
    cluster_name: str
    region: str
    geography: str
    cost_multiplier: float
    latency_ms: int
    cpu_available: float
    memory_gb_available: float
    gpu_available: int
    is_edge: bool
    supports_gpu: bool
    status: str


@dataclass
class SchedulingDecision:
    selected_cluster_id: str
    selected_cluster_name: str
    selected_region: str
    policy_used: str
    score: float
    rationale: str
    alternatives: int
    estimated_latency_ms: int
    estimated_cost_multiplier: float


class GlobalAgentScheduler:
    """
    Part 4: Schedules agents globally based on latency, cost, compliance, capacity.
    Cloud-agnostic — works with any cluster that's registered in the fabric.
    """

    POLICIES = {
        "latency":    "Minimum latency — select closest cluster to request origin",
        "cost":       "Minimum cost — select cheapest available cluster",
        "compliance": "Compliance-first — only use regions satisfying data residency",
        "capacity":   "Maximum available capacity — prevent hotspots",
        "region":     "Specific region affinity",
        "round_robin":"Even distribution across all healthy clusters",
    }

    def schedule(
        self, candidates: list[ClusterCandidate],
        policy: str, constraints: SchedulingConstraints,
    ) -> SchedulingDecision:
        # Filter by constraints
        eligible = self._apply_constraints(candidates, constraints)

        if not eligible:
            # Fallback: relax constraints and retry
            eligible = [c for c in candidates if c.status == "active"]
        if not eligible:
            return SchedulingDecision(
                selected_cluster_id="none", selected_cluster_name="none",
                selected_region="none", policy_used=policy, score=0.0,
                rationale="No eligible clusters available",
                alternatives=0, estimated_latency_ms=9999, estimated_cost_multiplier=99.0,
            )

        scorer = self._get_scorer(policy)
        scored = [(c, scorer(c)) for c in eligible]
        scored.sort(key=lambda x: -x[1])
        best, score = scored[0]

        return SchedulingDecision(
            selected_cluster_id=best.cluster_id,
            selected_cluster_name=best.cluster_name,
            selected_region=best.region,
            policy_used=policy,
            score=round(score, 3),
            rationale=self._explain(best, policy, constraints),
            alternatives=len(eligible) - 1,
            estimated_latency_ms=best.latency_ms,
            estimated_cost_multiplier=best.cost_multiplier,
        )

    def _apply_constraints(self, candidates: list[ClusterCandidate],
                            constraints: SchedulingConstraints) -> list[ClusterCandidate]:
        eligible = [c for c in candidates if c.status == "active"]

        if constraints.required_region:
            eligible = [c for c in eligible if c.region == constraints.required_region]

        if constraints.required_geography:
            eligible = [c for c in eligible if c.geography == constraints.required_geography]

        if constraints.compliance_requirement:
            allowed = COMPLIANCE_REGIONS.get(constraints.compliance_requirement, [])
            if allowed:
                eligible = [c for c in eligible if c.region in allowed]

        if constraints.require_gpu:
            eligible = [c for c in eligible if c.gpu_available > 0]

        if constraints.prefer_edge:
            edge = [c for c in eligible if c.is_edge]
            if edge: eligible = edge

        eligible = [c for c in eligible if c.cost_multiplier <= constraints.max_cost_multiplier]
        return eligible

    def _get_scorer(self, policy: str):
        if policy == "latency":
            return lambda c: 1.0 / max(c.latency_ms, 1)
        if policy == "cost":
            return lambda c: 1.0 / max(c.cost_multiplier, 0.01)
        if policy == "capacity":
            return lambda c: (c.cpu_available + c.memory_gb_available) / 100
        if policy == "compliance":
            return lambda c: 1.0 / max(c.cost_multiplier, 0.01)
        return lambda c: 1.0  # round_robin or default

    def _explain(self, c: ClusterCandidate, policy: str,
                  constraints: SchedulingConstraints) -> str:
        return (
            f"Selected {c.cluster_name} in {c.region} via {policy} policy. "
            f"Latency: {c.latency_ms}ms, cost: {c.cost_multiplier}×. "
            f"CPU available: {c.cpu_available:.1f} cores, Memory: {c.memory_gb_available:.1f}GB."
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 5: EDGE EXECUTION
# ═══════════════════════════════════════════════════════════════════════════════

EDGE_AGENT_TYPES = {
    "inference":    {"max_memory_mb": 512,  "max_cpu_m": 500, "description": "Low-latency inference"},
    "support":      {"max_memory_mb": 256,  "max_cpu_m": 250, "description": "Customer support agents"},
    "routing":      {"max_memory_mb": 128,  "max_cpu_m": 100, "description": "Request routing agents"},
    "gateway":      {"max_memory_mb": 256,  "max_cpu_m": 250, "description": "API gateway agents"},
    "cache_proxy":  {"max_memory_mb": 512,  "max_cpu_m": 500, "description": "Caching proxy agents"},
}


@dataclass
class EdgeDeploymentPlan:
    agent_name: str
    agent_type: str
    selected_edges: list[str]   # region names
    k8s_manifest: str
    estimated_p50_latency_ms: int
    scale_to_zero: bool
    cost_per_month_usd: float


class EdgeExecutionEngine:
    """
    Part 5: Deploy lightweight agents to edge clusters close to users.
    Edge agents have strict resource limits to stay fast and cheap.
    """

    def plan_edge_deployment(self, agent_name: str, agent_type: str,
                              user_regions: list[str]) -> EdgeDeploymentPlan:
        profile = EDGE_AGENT_TYPES.get(agent_type, EDGE_AGENT_TYPES["inference"])
        edge_regions = [r for r in GLOBAL_REGIONS
                        if r["edge"] and r["name"] in user_regions]
        if not edge_regions:
            edge_regions = [r for r in GLOBAL_REGIONS if r["edge"]][:3]

        selected = [r["name"] for r in edge_regions[:3]]

        # Generate a DaemonSet-lite manifest for edge
        manifest = f"""# Edge deployment: {agent_name} ({agent_type})
# Regions: {', '.join(selected)}
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {agent_name}-edge
  namespace: aura-edge
spec:
  replicas: 1
  selector:
    matchLabels:
      app: {agent_name}-edge
      tier: edge
  template:
    metadata:
      labels:
        app: {agent_name}-edge
        tier: edge
    spec:
      tolerations:
        - key: "node.kubernetes.io/edge"
          operator: "Exists"
      containers:
        - name: {agent_name}
          image: aura-registry/{agent_name}:edge
          resources:
            requests:
              cpu: {profile['max_cpu_m'] // 2}m
              memory: {profile['max_memory_mb'] // 2}Mi
            limits:
              cpu: {profile['max_cpu_m']}m
              memory: {profile['max_memory_mb']}Mi
"""
        # Estimate: 1 small edge pod per region ≈ $5/month
        cost = len(selected) * 5.0
        avg_latency = sum(
            r["latency_ms"] for r in GLOBAL_REGIONS if r["name"] in selected
        ) // max(len(selected), 1)

        return EdgeDeploymentPlan(
            agent_name=agent_name, agent_type=agent_type,
            selected_edges=selected, k8s_manifest=manifest,
            estimated_p50_latency_ms=avg_latency,
            scale_to_zero=True, cost_per_month_usd=cost,
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 6: GLOBAL LOAD BALANCER
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class RoutingDecision:
    target_cluster_id: str
    target_region: str
    policy: str
    rationale: str
    failover_available: bool
    canary_active: bool
    traffic_splits: list[dict]


class GlobalLoadBalancer:
    """
    Part 6: Routes requests to the optimal cluster/region/deployment.
    Supports latency-based, cost-based, canary, and compliance-aware routing.
    """

    def route(self, agent_name: str, org_id: Optional[str],
               routes: list[dict], cluster_health: dict) -> RoutingDecision:
        active_routes = [r for r in routes if r.get("is_active")]
        if not active_routes:
            return RoutingDecision(
                target_cluster_id="none", target_region="none",
                policy="fallback", rationale="No active routes configured",
                failover_available=False, canary_active=False, traffic_splits=[],
            )

        route = active_routes[0]
        policy = route.get("routing_policy", "latency")
        primary = str(route.get("primary_cluster_id", ""))
        failover = str(route.get("failover_cluster_id", ""))
        splits = route.get("traffic_splits") or []

        # Check primary health
        primary_health = cluster_health.get(primary, {})
        primary_ok = primary_health.get("status") in ("active", "healthy") if primary_health else True

        if not primary_ok and failover:
            return RoutingDecision(
                target_cluster_id=failover, target_region="failover",
                policy="failover", rationale=f"Primary cluster {primary} unhealthy — using failover",
                failover_available=True, canary_active=False, traffic_splits=[],
            )

        canary_active = bool(splits and len(splits) > 1)

        return RoutingDecision(
            target_cluster_id=primary,
            target_region=primary_health.get("region", "unknown"),
            policy=policy,
            rationale=f"Primary cluster healthy — routing via {policy} policy",
            failover_available=bool(failover),
            canary_active=canary_active,
            traffic_splits=splits,
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 7: SERVICE MESH
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class ServiceMeshConfig:
    provider: str           # istio | linkerd | cilium | custom
    mtls_enabled: bool
    retry_attempts: int
    circuit_breaker_threshold: float
    traffic_splits: list[dict]
    service_discovery: str  # dns | consul | k8s-native


@dataclass
class MeshPolicy:
    name: str
    source_service: str
    destination_service: str
    mtls_required: bool
    retry_config: dict
    circuit_breaker: dict
    rate_limit: Optional[dict]


class ServiceMeshEngine:
    """
    Part 7: Service mesh abstraction — compatible with Istio, Linkerd, future providers.
    All mesh config is generated as provider-agnostic specs first, then translated.
    """

    PROVIDERS = {
        "istio":   "Full-featured service mesh with advanced traffic management",
        "linkerd": "Lightweight, security-focused service mesh",
        "cilium":  "eBPF-based networking with service mesh capabilities",
        "custom":  "Custom provider adapter",
    }

    def generate_istio_virtual_service(
        self, service_name: str, namespace: str,
        destinations: list[dict], retries: int = 3
    ) -> str:
        dest_yaml = "\n".join([
            f"      - destination:\n          host: {d['host']}\n          port:\n            number: 80\n        weight: {d['weight']}"
            for d in destinations
        ])
        return f"""apiVersion: networking.istio.io/v1alpha3
kind: VirtualService
metadata:
  name: {service_name}-vs
  namespace: {namespace}
spec:
  hosts:
    - {service_name}
  http:
    - retries:
        attempts: {retries}
        perTryTimeout: 30s
        retryOn: gateway-error,connect-failure,refused-stream
      route:
{dest_yaml}
"""

    def generate_peer_authentication(self, namespace: str) -> str:
        """Part 17: mTLS enforcement for all services in namespace."""
        return f"""apiVersion: security.istio.io/v1beta1
kind: PeerAuthentication
metadata:
  name: default
  namespace: {namespace}
spec:
  mtls:
    mode: STRICT
"""

    def generate_circuit_breaker(self, service_name: str, namespace: str) -> str:
        return f"""apiVersion: networking.istio.io/v1alpha3
kind: DestinationRule
metadata:
  name: {service_name}-cb
  namespace: {namespace}
spec:
  host: {service_name}
  trafficPolicy:
    outlierDetection:
      consecutiveGatewayErrors: 5
      interval: 30s
      baseEjectionTime: 30s
      maxEjectionPercent: 50
    connectionPool:
      http:
        http1MaxPendingRequests: 100
        http2MaxRequests: 1000
"""

    def translate_config(self, mesh_config: ServiceMeshConfig) -> dict:
        """Translate provider-agnostic config to provider-specific manifests."""
        return {
            "provider": mesh_config.provider,
            "mtls_enabled": mesh_config.mtls_enabled,
            "retry_attempts": mesh_config.retry_attempts,
            "manifests": [
                "peer-authentication.yaml",
                "virtual-service.yaml",
                "destination-rule.yaml",
            ],
        }


# ═══════════════════════════════════════════════════════════════════════════════
# PARTS 22 & 23: FABRIC CONTROL PLANE + DATA PLANE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class ControlPlaneState:
    total_clusters: int
    total_regions: int
    total_deployments: int
    active_deployments: int
    total_agents: int
    global_cpu_utilization_pct: float
    global_memory_utilization_pct: float
    pending_scheduling: int
    active_failovers: int


class FabricControlPlane:
    """
    Part 22: Control plane — scheduling decisions, policy enforcement, cluster discovery.
    Read-heavy, low-latency, eventually consistent.
    """

    def get_state(self, clusters: list[dict],
                   deployments: list[dict]) -> ControlPlaneState:
        active_clusters = [c for c in clusters if c.get("status") == "active"]
        regions = set(c.get("region_id") for c in clusters)
        active_deps = [d for d in deployments if d.get("status") == "active"]

        total_cpu = sum(c.get("total_cpu", 0) or 0 for c in active_clusters)
        used_cpu = sum(c.get("used_cpu", 0) for c in active_clusters)
        total_mem = sum(c.get("total_memory_gb", 0) or 0 for c in active_clusters)
        used_mem = sum(c.get("used_memory_gb", 0) for c in active_clusters)

        return ControlPlaneState(
            total_clusters=len(clusters),
            total_regions=len(regions),
            total_deployments=len(deployments),
            active_deployments=len(active_deps),
            total_agents=sum(c.get("active_pods", 0) for c in active_clusters),
            global_cpu_utilization_pct=round(used_cpu / max(total_cpu, 1) * 100, 1),
            global_memory_utilization_pct=round(used_mem / max(total_mem, 1) * 100, 1),
            pending_scheduling=len([d for d in deployments if d.get("status") == "pending"]),
            active_failovers=0,
        )


@dataclass
class DataPlaneMetrics:
    requests_per_second: float
    active_connections: int
    p50_latency_ms: float
    p99_latency_ms: float
    error_rate_pct: float
    bytes_transmitted_mb: float


class FabricDataPlane:
    """
    Part 23: Data plane — actual execution, routing, inter-service communication.
    High throughput, write-heavy, strongly consistent for critical paths.
    """

    def compute_metrics(self, health_records: list[dict]) -> DataPlaneMetrics:
        if not health_records:
            return DataPlaneMetrics(0, 0, 0, 0, 0, 0)

        rps = sum(h.get("request_rate", 0) or 0 for h in health_records)
        latencies_p50 = [h.get("p99_latency_ms", 0) or 0 for h in health_records]
        errors = [h.get("error_rate_pct", 0) or 0 for h in health_records]
        avg_latency = sum(latencies_p50) / len(latencies_p50) if latencies_p50 else 0
        avg_error = sum(errors) / len(errors) if errors else 0

        return DataPlaneMetrics(
            requests_per_second=round(rps, 1),
            active_connections=int(rps * 2),
            p50_latency_ms=round(avg_latency * 0.5, 1),
            p99_latency_ms=round(avg_latency, 1),
            error_rate_pct=round(avg_error, 2),
            bytes_transmitted_mb=round(rps * 10 / 1024, 2),
        )
