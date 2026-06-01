"""
Parts 2, 6, 7, 13, 17: Publishing pipeline, licensing, pricing, certification, security.

Part 2  — Publishing Pipeline (validation, certification, security scan, publish flow)
Part 6  — Licensing Engine (MIT, Apache, GPL, Commercial, Private, Enterprise, Custom)
Part 7  — Pricing Engine (free, one_time, monthly, usage_based, enterprise)
Part 13 — Trust & Certification (Verified, Certified, Bronze→Elite tiers)
Part 17 — Security & Compliance (secret detection, dependency audit, malware patterns)
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional


# ═══════════════════════════════════════════════════════════════════════════════
# PART 17: SECURITY SCANNER
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class SecurityFinding:
    severity: str   # critical | high | medium | low | info
    code: str
    message: str
    file: Optional[str] = None


@dataclass
class SecurityScanResult:
    passed: bool
    score: float          # 0-100
    findings: list[SecurityFinding]
    hardcoded_secrets: int
    dangerous_patterns: int
    dependency_issues: int


_DANGEROUS_PATTERNS = [
    (r'\beval\s*\(\s*input\b', "critical", "CODE_INJECTION", "eval() called on user input"),
    (r'\bexec\s*\(\s*input\b', "critical", "CODE_INJECTION", "exec() called on user input"),
    (r'\bsubprocess\.call\s*\(\s*input\b', "high", "CMD_INJECTION", "subprocess called with user input"),
    (r'(?:api_key|secret|password)\s*=\s*["\'][a-zA-Z0-9_\-]{20,}["\']',
     "critical", "HARDCODED_SECRET", "Hardcoded credential detected"),
    (r'requests\.get\s*\(\s*input\b', "medium", "SSRF", "Potential SSRF via user-controlled URL"),
    (r'\bpickle\.loads?\b', "high", "UNSAFE_DESERIALIZATION", "pickle.load() can execute arbitrary code"),
    (r'\byaml\.load\s*\([^)]*Loader', "medium", "UNSAFE_YAML", "yaml.load without SafeLoader"),
    (r'os\.system\s*\(', "high", "CMD_INJECTION", "os.system() usage detected"),
    (r'__import__\s*\(', "medium", "DYNAMIC_IMPORT", "Dynamic import may load untrusted modules"),
]

_BLOCKED_PACKAGES = {"pyarmor", "pycryptodomex", "cryptography>=38"}  # only flag if exact suspicious combos


class SecurityScanner:
    """Part 17: Static security analysis for marketplace publishing."""

    def scan(self, source_text: str, requirements: list[str],
             aura_package_yaml: str = "") -> SecurityScanResult:
        findings: list[SecurityFinding] = []
        hardcoded = 0
        dangerous = 0

        for pattern, severity, code, message in _DANGEROUS_PATTERNS:
            matches = re.findall(pattern, source_text, re.IGNORECASE)
            if matches:
                findings.append(SecurityFinding(severity=severity, code=code, message=message))
                if code == "HARDCODED_SECRET": hardcoded += len(matches)
                else: dangerous += len(matches)

        # Dependency audit
        dep_issues = 0
        for req in requirements:
            if any(pkg.lower() in req.lower() for pkg in _BLOCKED_PACKAGES):
                findings.append(SecurityFinding("medium", "SUSPICIOUS_PACKAGE",
                    f"Potentially suspicious dependency: {req[:60]}"))
                dep_issues += 1

        # Score
        critical = sum(1 for f in findings if f.severity == "critical")
        high = sum(1 for f in findings if f.severity == "high")
        score = max(0, 100 - critical * 30 - high * 15 - dep_issues * 10)
        passed = critical == 0 and hardcoded == 0

        return SecurityScanResult(
            passed=passed, score=score, findings=findings,
            hardcoded_secrets=hardcoded,
            dangerous_patterns=dangerous,
            dependency_issues=dep_issues,
        )


# ═══════════════════════════════════════════════════════════════════════════════
# PART 13: CERTIFICATION ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class CertificationResult:
    tier: str         # bronze | silver | gold | platinum | elite
    badges: list[str]
    security_score: float
    quality_score: float
    compatibility_score: float
    scan_results: dict


# Tier thresholds
_TIER_THRESHOLDS = [
    (90, "elite",    ["verified", "certified", "optimized", "secure", "elite"]),
    (80, "platinum", ["verified", "certified", "secure", "platinum"]),
    (70, "gold",     ["verified", "certified", "gold"]),
    (60, "silver",   ["verified", "silver"]),
    (0,  "bronze",   ["bronze"]),
]


class CertificationEngine:
    """Part 13: Determine trust tier and badges from scores."""

    def certify(
        self,
        security_scan: SecurityScanResult,
        install_count: int,
        avg_rating: float,
        compatibility_score: float,
        has_docs: bool,
        has_tests: bool,
    ) -> CertificationResult:
        security_score = security_scan.score
        quality_score = self._quality_score(install_count, avg_rating, has_docs, has_tests)

        overall = (security_score * 0.40 + quality_score * 0.35 + compatibility_score * 0.25)

        tier = "bronze"
        badges: list[str] = []
        for threshold, t, b in _TIER_THRESHOLDS:
            if overall >= threshold:
                tier = t
                badges = b
                break

        return CertificationResult(
            tier=tier, badges=badges,
            security_score=round(security_score, 1),
            quality_score=round(quality_score, 1),
            compatibility_score=round(compatibility_score, 1),
            scan_results={
                "findings": len(security_scan.findings),
                "hardcoded_secrets": security_scan.hardcoded_secrets,
                "dangerous_patterns": security_scan.dangerous_patterns,
                "passed": security_scan.passed,
            },
        )

    def _quality_score(self, installs: int, rating: float, has_docs: bool, has_tests: bool) -> float:
        score = 50.0
        if installs >= 100: score += 20
        elif installs >= 10: score += 10
        elif installs >= 1: score += 5
        if rating >= 4.5: score += 20
        elif rating >= 4.0: score += 15
        elif rating >= 3.5: score += 10
        if has_docs: score += 5
        if has_tests: score += 5
        return min(score, 100)


# ═══════════════════════════════════════════════════════════════════════════════
# PART 6: LICENSING ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class LicenseProfile:
    license_type: str
    allows_commercial: bool
    allows_modification: bool
    allows_distribution: bool
    requires_attribution: bool
    enterprise_only: bool
    summary: str


_LICENSE_PROFILES: dict[str, LicenseProfile] = {
    "mit": LicenseProfile("mit", True, True, True, False, False,
                          "Permissive. Use in any project with attribution."),
    "apache": LicenseProfile("apache", True, True, True, True, False,
                             "Permissive with patent protection. Attribution required."),
    "gpl": LicenseProfile("gpl", True, True, True, True, False,
                          "Copyleft. Derivative works must use GPL."),
    "commercial": LicenseProfile("commercial", True, False, False, False, False,
                                 "Paid license. No redistribution without permission."),
    "private": LicenseProfile("private", False, False, False, False, False,
                              "All rights reserved. Internal use only."),
    "enterprise": LicenseProfile("enterprise", True, False, True, False, True,
                                 "Enterprise only. Custom terms apply."),
    "custom": LicenseProfile("custom", True, True, True, False, False,
                             "Custom license terms defined by publisher."),
}


class LicensingEngine:
    def get_profile(self, license_type: str) -> LicenseProfile:
        return _LICENSE_PROFILES.get(license_type, _LICENSE_PROFILES["custom"])

    def validate_access(self, license_type: str, org_id: Optional[str] = None,
                        is_paid: bool = False) -> tuple[bool, str]:
        profile = self.get_profile(license_type)
        if profile.enterprise_only and not org_id:
            return False, "Enterprise license requires organization membership"
        if license_type == "private":
            return False, "Private agent — not available for public install"
        return True, "Access granted"

    def all_licenses(self) -> list[dict]:
        return [
            {"type": k, "allows_commercial": v.allows_commercial,
             "requires_attribution": v.requires_attribution,
             "enterprise_only": v.enterprise_only,
             "summary": v.summary}
            for k, v in _LICENSE_PROFILES.items()
        ]


# ═══════════════════════════════════════════════════════════════════════════════
# PART 7: PRICING ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class PricingPlan:
    model: str             # free | one_time | monthly | usage_based | enterprise
    display: str
    price_usd: Optional[float]
    per_request_usd: Optional[float]
    trial_days: int
    platform_fee_pct: float
    publisher_net_pct: float


PLATFORM_FEE_PCT = 20.0
PUBLISHER_NET_PCT = 80.0


class PricingEngine:
    """Part 7: Validate and compute pricing splits."""

    def build_plan(self, pricing_dict: dict) -> PricingPlan:
        model = pricing_dict.get("model", "free")
        price = pricing_dict.get("price_usd")
        per_req = pricing_dict.get("per_request_usd")
        trial = pricing_dict.get("trial_days", 0)

        displays = {
            "free": "Free",
            "one_time": f"${price:.2f} one-time" if price else "One-time purchase",
            "monthly": f"${price:.2f}/month" if price else "Monthly subscription",
            "usage_based": f"${per_req:.4f}/request" if per_req else "Pay per use",
            "enterprise": "Enterprise — contact us",
        }

        return PricingPlan(
            model=model,
            display=displays.get(model, model),
            price_usd=price,
            per_request_usd=per_req,
            trial_days=trial,
            platform_fee_pct=PLATFORM_FEE_PCT,
            publisher_net_pct=PUBLISHER_NET_PCT,
        )

    def calculate_revenue_split(self, gross_usd: float, contributor_splits: list[dict]) -> list[dict]:
        """
        Split gross revenue: platform 20%, remaining 80% split among contributors.
        contributor_splits: [{name, share_pct (of publisher 80%)}]
        """
        platform_fee = round(gross_usd * PLATFORM_FEE_PCT / 100, 6)
        publisher_pool = gross_usd - platform_fee

        result = [{"name": "Aura Platform", "role": "platform",
                   "pct": PLATFORM_FEE_PCT, "amount": platform_fee}]

        if contributor_splits:
            total_share = sum(s.get("share_pct", 0) for s in contributor_splits)
            for c in contributor_splits:
                share = c.get("share_pct", 0) / max(total_share, 1)
                amount = round(publisher_pool * share, 6)
                result.append({"name": c.get("name", "Unknown"),
                                "role": c.get("role", "creator"),
                                "pct": round(share * 100, 2), "amount": amount})
        else:
            result.append({"name": "Publisher", "role": "creator",
                           "pct": PUBLISHER_NET_PCT, "amount": publisher_pool})

        return result


# ═══════════════════════════════════════════════════════════════════════════════
# PART 2: PUBLISHING PIPELINE
# ═══════════════════════════════════════════════════════════════════════════════

@dataclass
class PublishValidationResult:
    can_publish: bool
    status: str   # pending_review | published | rejected
    issues: list[dict]
    certification: CertificationResult
    security: SecurityScanResult
    pricing_plan: PricingPlan


class PublishingPipeline:
    """
    Part 2: Full publishing validation flow.
    Agent → Validate → Certify → Security Scan → Publish decision.
    """

    def __init__(self):
        self._scanner = SecurityScanner()
        self._certifier = CertificationEngine()
        self._pricing = PricingEngine()
        self._licensing = LicensingEngine()

    def run(
        self,
        name: str,
        description: str,
        capabilities: list[str],
        pricing_dict: dict,
        license_type: str,
        source_text: str = "",
        requirements: list[str] = None,
        compatibility_score: float = 70.0,
        has_docs: bool = False,
        org_id: Optional[str] = None,
    ) -> PublishValidationResult:
        issues: list[dict] = []
        requirements = requirements or []

        # 1. Basic validation
        if not name or len(name.strip()) < 3:
            issues.append({"level": "error", "message": "Name must be at least 3 characters"})
        if not description or len(description.strip()) < 20:
            issues.append({"level": "error", "message": "Description must be at least 20 characters"})
        if not capabilities:
            issues.append({"level": "warning", "message": "No capabilities declared — add at least one"})

        # 2. License check
        ok, reason = self._licensing.validate_access(license_type, org_id)
        if not ok:
            issues.append({"level": "error", "message": reason})

        # 3. Pricing validation
        plan = self._pricing.build_plan(pricing_dict)
        if plan.model in ("one_time", "monthly") and not plan.price_usd:
            issues.append({"level": "error", "message": "Price must be set for paid listings"})
        if plan.model == "usage_based" and not plan.per_request_usd:
            issues.append({"level": "error", "message": "Per-request price required for usage-based listing"})

        # 4. Security scan
        scan = self._scanner.scan(source_text, requirements)
        if not scan.passed:
            critical_findings = [f for f in scan.findings if f.severity == "critical"]
            for f in critical_findings:
                issues.append({"level": "error", "message": f.message, "code": f.code})

        # 5. Certification
        cert = self._certifier.certify(
            security_scan=scan, install_count=0, avg_rating=0.0,
            compatibility_score=compatibility_score,
            has_docs=has_docs, has_tests=False,
        )

        error_count = sum(1 for i in issues if i.get("level") == "error")
        can_publish = error_count == 0
        status = "pending_review" if can_publish else "rejected"

        return PublishValidationResult(
            can_publish=can_publish, status=status, issues=issues,
            certification=cert, security=scan, pricing_plan=plan,
        )
