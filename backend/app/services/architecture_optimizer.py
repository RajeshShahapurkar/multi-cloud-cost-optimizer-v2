from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

OPTIMIZATION_GOAL_WEIGHTS: dict[str, dict[str, float]] = {
    "balanced": {
        "cost_efficiency": 0.20,
        "technical_compatibility": 0.20,
        "performance_suitability": 0.15,
        "scalability": 0.15,
        "deployment_simplicity": 0.10,
        "reliability": 0.10,
        "security": 0.05,
        "maintenance_simplicity": 0.05,
    },
    "lowest_cost": {
        "cost_efficiency": 0.40,
        "technical_compatibility": 0.15,
        "deployment_simplicity": 0.15,
        "maintenance_simplicity": 0.15,
        "performance_suitability": 0.05,
        "scalability": 0.05,
        "reliability": 0.05,
    },
    "highest_scalability": {
        "scalability": 0.35,
        "performance_suitability": 0.25,
        "reliability": 0.15,
        "technical_compatibility": 0.10,
        "security": 0.10,
        "cost_efficiency": 0.05,
    },
    "simplicity": {
        "deployment_simplicity": 0.35,
        "maintenance_simplicity": 0.30,
        "technical_compatibility": 0.15,
        "cost_efficiency": 0.10,
        "reliability": 0.05,
        "scalability": 0.05,
    },
    "enterprise": {
        "security": 0.25,
        "reliability": 0.25,
        "scalability": 0.20,
        "technical_compatibility": 0.15,
        "performance_suitability": 0.10,
        "cost_efficiency": 0.05,
    },
}

# Base provider platform characteristics (0 to 100)
PROVIDER_BASE_DIMENSIONS: dict[str, dict[str, float]] = {
    "aws": {
        "performance_suitability": 94.0,
        "scalability": 98.0,
        "reliability": 96.0,
        "security": 96.0,
        "deployment_simplicity": 72.0,  # Steeper IAM / VPC learning curve
        "maintenance_simplicity": 78.0,
        "regional_availability": 98.0,  # 32+ global regions
    },
    "azure": {
        "performance_suitability": 90.0,
        "scalability": 95.0,
        "reliability": 94.0,
        "security": 96.0,
        "deployment_simplicity": 70.0,
        "maintenance_simplicity": 76.0,
        "regional_availability": 98.0,
    },
    "gcp": {
        "performance_suitability": 95.0,
        "scalability": 97.0,
        "reliability": 95.0,
        "security": 94.0,
        "deployment_simplicity": 84.0,  # Cloud Run is very simple
        "maintenance_simplicity": 86.0,
        "regional_availability": 95.0,
    },
    "oracle": {
        "performance_suitability": 86.0,
        "scalability": 88.0,
        "reliability": 90.0,
        "security": 92.0,
        "deployment_simplicity": 68.0,
        "maintenance_simplicity": 74.0,
        "regional_availability": 88.0,
    },
    "ibm": {
        "performance_suitability": 84.0,
        "scalability": 86.0,
        "reliability": 90.0,
        "security": 94.0,
        "deployment_simplicity": 68.0,
        "maintenance_simplicity": 72.0,
        "regional_availability": 84.0,
    },
    "digitalocean": {
        "performance_suitability": 82.0,
        "scalability": 80.0,
        "reliability": 88.0,
        "security": 84.0,
        "deployment_simplicity": 92.0,  # Very straightforward
        "maintenance_simplicity": 90.0,
        "regional_availability": 82.0,
    },
    "cloudflare": {
        "performance_suitability": 96.0,  # Edge V8 0ms cold starts
        "scalability": 96.0,
        "reliability": 96.0,
        "security": 96.0,
        "deployment_simplicity": 94.0,  # Cloudflare Pages zero-config Git push
        "maintenance_simplicity": 94.0,  # 0 server ops
        "regional_availability": 99.0,  # 300+ anycast locations
    },
    "render": {
        "performance_suitability": 84.0,
        "scalability": 82.0,
        "reliability": 88.0,
        "security": 85.0,
        "deployment_simplicity": 96.0,  # Best-in-class Git push simplicity
        "maintenance_simplicity": 94.0,
        "regional_availability": 78.0,
    },
    "vercel": {
        "performance_suitability": 95.0,  # Next.js edge caching
        "scalability": 94.0,
        "reliability": 94.0,
        "security": 90.0,
        "deployment_simplicity": 98.0,  # Zero-config Git deployments
        "maintenance_simplicity": 96.0,
        "regional_availability": 96.0,
    },
}


@dataclass
class DimensionScores:
    cost_efficiency: float
    performance_suitability: float
    scalability: float
    reliability: float
    security: float
    deployment_simplicity: float
    maintenance_simplicity: float
    technical_compatibility: float
    regional_availability: float


@dataclass
class CandidateArchitecture:
    provider_id: str
    provider_name: str
    composite_score: float  # 0 to 100
    rank: int
    dimension_scores: DimensionScores
    services: list[dict[str, Any]]
    monthly_cost_min: float
    monthly_cost_max: float
    formatted_cost_range: str
    complexity_rating: str  # "low" | "medium" | "high"
    scalability_rating: str  # "low" | "medium" | "high"
    optimization_goal: str
    key_tradeoff: str

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["dimension_scores"] = asdict(self.dimension_scores)
        return data


class MultiObjectiveArchitectureOptimizer:
    """
    Evaluates candidate cloud architectures across 9 dimensions,
    weighting trade-offs according to user optimization preferences.
    """

    def optimize_architectures(
        self,
        provider_evaluations: dict[str, Any],
        cost_estimates: dict[str, Any],
        ml_suitability_scores: dict[str, float],
        optimization_goal: str = "balanced",
    ) -> list[CandidateArchitecture]:
        goal = optimization_goal.lower()
        if goal not in OPTIMIZATION_GOAL_WEIGHTS:
            goal = "balanced"
        weights = OPTIMIZATION_GOAL_WEIGHTS[goal]

        # Determine lowest cost for cost efficiency normalization
        costs = [
            getattr(cost_estimates.get(pid), "total_monthly_usd_min", 20.0)
            for pid in provider_evaluations
        ]
        min_cost = min(costs) if costs else 5.0

        candidates: list[CandidateArchitecture] = []

        for pid, eval_res in provider_evaluations.items():
            base_dims = PROVIDER_BASE_DIMENSIONS.get(pid, PROVIDER_BASE_DIMENSIONS["aws"])
            cost_est = cost_estimates.get(pid)
            cost_val = getattr(cost_est, "total_monthly_usd_min", 20.0) if cost_est else 20.0
            cost_max = getattr(cost_est, "total_monthly_usd_max", 50.0) if cost_est else 50.0
            formatted_cost = getattr(cost_est, "formatted_range", f"${cost_val:.2f} - ${cost_max:.2f} / month")

            # 1. Calculate Cost Efficiency score (0 to 100)
            # Higher score for lower cost relative to min feasible
            if cost_val == 0.0:
                cost_efficiency = 99.0  # Free tier
            else:
                cost_ratio = min_cost / max(cost_val, 0.01)
                cost_efficiency = max(20.0, min(95.0, round(cost_ratio * 90.0, 1)))

            # 2. Technical Compatibility (from ML suitability score)
            tech_compat = float(ml_suitability_scores.get(pid, 75.0))

            # 3. Assemble Dimension Scores
            dim_scores = DimensionScores(
                cost_efficiency=cost_efficiency,
                performance_suitability=base_dims["performance_suitability"],
                scalability=base_dims["scalability"],
                reliability=base_dims["reliability"],
                security=base_dims["security"],
                deployment_simplicity=base_dims["deployment_simplicity"],
                maintenance_simplicity=base_dims["maintenance_simplicity"],
                technical_compatibility=tech_compat,
                regional_availability=base_dims["regional_availability"],
            )

            # 4. Multi-Objective Weighted Sum
            composite = 0.0
            total_weight = 0.0
            dim_dict = asdict(dim_scores)

            for dim_name, weight in weights.items():
                if dim_name in dim_dict:
                    composite += dim_dict[dim_name] * weight
                    total_weight += weight

            final_score = round(composite / max(total_weight, 0.01), 1)

            # Rating labels
            if base_dims["deployment_simplicity"] >= 90.0:
                complexity_rating = "low"
            elif base_dims["deployment_simplicity"] >= 75.0:
                complexity_rating = "medium"
            else:
                complexity_rating = "high"

            if base_dims["scalability"] >= 92.0:
                scalability_rating = "high"
            elif base_dims["scalability"] >= 80.0:
                scalability_rating = "medium"
            else:
                scalability_rating = "low"

            # Key trade-off formulation
            tradeoff = self._determine_key_tradeoff(pid, dim_scores, cost_val)

            candidates.append(
                CandidateArchitecture(
                    provider_id=pid,
                    provider_name=getattr(eval_res, "provider_name", pid.upper()),
                    composite_score=final_score,
                    rank=0,  # Will be populated after sorting
                    dimension_scores=dim_scores,
                    services=getattr(eval_res, "services", []),
                    monthly_cost_min=cost_val,
                    monthly_cost_max=cost_max,
                    formatted_cost_range=formatted_cost,
                    complexity_rating=complexity_rating,
                    scalability_rating=scalability_rating,
                    optimization_goal=goal,
                    key_tradeoff=tradeoff,
                )
            )

        # Sort descending by composite multi-objective score
        candidates.sort(key=lambda x: x.composite_score, reverse=True)
        for i, cand in enumerate(candidates, start=1):
            cand.rank = i

        return candidates

    def _determine_key_tradeoff(
        self, pid: str, dims: DimensionScores, cost_usd: float
    ) -> str:
        if pid in ("render", "vercel", "digitalocean"):
            return "Exceptional developer simplicity and rapid deployment, but limited to standard regional availability compared to hyperscalers."
        elif pid == "cloudflare":
            return "Ultra-low latency edge performance with zero egress fees, but requires stateless V8 isolate architecture."
        elif pid == "oracle":
            return "Industry-leading Always Free compute allowances, but portal UI requires navigation familiarity."
        else:
            return "Vast enterprise service catalogue and unlimited scalability, but requires configuring IAM roles and VPC networking."


# Global singleton instance
architecture_optimizer = MultiObjectiveArchitectureOptimizer()
