from __future__ import annotations

from dataclasses import asdict
from typing import Any
from app.services.architecture_optimizer import CandidateArchitecture


class RecommendationExplainer:
    """
    Transparent Recommendation Explanation Engine.
    Grounds architectural rationale in repository evidence,
    and explicitly separates Detected Facts, ML Predictions, and Operational Assumptions.
    """

    def generate_explanation(
        self,
        winner: CandidateArchitecture,
        alternatives: list[CandidateArchitecture],
        repo_profile: dict[str, Any],
        ai_insights: Any | None = None,
        ml_prediction: dict[str, Any] | None = None,
        pricing_estimate: Any | None = None,
    ) -> dict[str, Any]:
        pid = winner.provider_id
        pname = winner.provider_name
        lang = str(repo_profile.get("primary_language", "Software")).capitalize()
        archetype = str(repo_profile.get("archetype", "general_application"))
        frameworks = repo_profile.get("frameworks", [])
        databases = repo_profile.get("databases", [])
        is_docker = repo_profile.get("is_containerized", False)

        # 1. Concrete Influencing Characteristics
        influencing_factors: list[str] = [
            f"Primary programming language detected: {lang}",
            f"Architecture classification archetype: {archetype.replace('_', ' ').title()}",
        ]
        if frameworks:
            influencing_factors.append(f"Framework dependencies identified: {', '.join(frameworks)}")
        if databases:
            influencing_factors.append(f"Data persistence dependencies identified: {', '.join(databases)}")
        if is_docker:
            influencing_factors.append("Containerization artifacts (Dockerfile / docker-compose) present in repository")

        # 2. Detailed Rationale
        why_suitable: list[str] = []
        if pid in ("aws", "gcp", "azure"):
            why_suitable.append(
                f"{pname} achieved the top multi-objective score ({winner.composite_score}/100) "
                f"due to its enterprise scalability ({winner.dimension_scores.scalability}/100), "
                f"comprehensive native container execution, and dedicated database support."
            )
            why_suitable.append(
                f"Native integration with {lang} runtime environments enables seamless CI/CD continuous deployment."
            )
        elif pid in ("render", "digitalocean"):
            why_suitable.append(
                f"{pname} scored highest ({winner.composite_score}/100) due to exceptional deployment simplicity "
                f"({winner.dimension_scores.deployment_simplicity}/100) and predictable monthly flat pricing "
                f"without unexpected egress fee volatility."
            )
            why_suitable.append(
                "Ideal operational fit for teams prioritizing rapid release velocity over complex cloud infrastructure management."
            )
        elif pid in ("vercel", "cloudflare"):
            why_suitable.append(
                f"{pname} provided the best architectural fit for edge delivery and fast cold starts, "
                f"maximizing developer productivity with zero server management overhead."
            )
            why_suitable.append(
                "Global edge distribution and atomic git previews deliver optimal end-user latency and streamlined developer experience."
            )
        elif pid == "oracle":
            why_suitable.append(
                f"{pname} achieved top cost efficiency ({winner.dimension_scores.cost_efficiency}/100) "
                f"by leveraging OCI's Always Free compute and 20 GB database allowances."
            )
            why_suitable.append(
                "Provides generous baseline resource availability with substantial compute headroom for growth."
            )
        else:
            why_suitable.append(
                f"{pname} achieved a composite multi-objective score of {winner.composite_score}/100 "
                f"matching the requirements of your {lang} application."
            )
            why_suitable.append(
                f"Well-suited for the {winner.optimization_goal.replace('_', ' ').title()} optimization objective."
            )

        if len(why_suitable) < 2:
            why_suitable.append(
                f"Composite suitability score of {winner.composite_score}/100 closely matches the detected {lang} application requirements."
            )

        # 3. Advantages & Disadvantages
        advantages: list[str] = []
        disadvantages: list[str] = []

        if pid == "aws":
            advantages = [
                "Widest ecosystem of managed services, messaging queues, and automated scaling options.",
                "AWS App Runner provides managed container execution without Kubernetes complexity.",
                "Amazon RDS provides automated daily snapshots, point-in-time recovery, and read replicas.",
            ]
            disadvantages = [
                "IAM permissions and VPC security group configuration introduce a steeper learning curve for beginners.",
                "Data transfer out charges apply beyond the 100 GB monthly free allowance.",
            ]
        elif pid == "gcp":
            advantages = [
                "Google Cloud Run provides industry-best scale-to-zero container runtime, eliminating idle server costs.",
                "2 Million free monthly requests and generous vCPU-seconds recurring free tier.",
                "Simple project-level access control and integrated Cloud Build pipelines.",
            ]
            disadvantages = [
                "Cloud SQL shared-tier instances have fixed compute limits for high-traffic write surges.",
                "Smaller third-party marketplace ecosystem compared to AWS.",
            ]
        elif pid == "azure":
            advantages = [
                "Azure Container Apps provides serverless microservice execution with built-in KEDA autoscaling.",
                "Deep integration with GitHub Actions and Microsoft developer toolchains.",
                "Strong enterprise identity management via Microsoft Entra ID (Azure AD).",
            ]
            disadvantages = [
                "Azure portal interface can be complex for developers seeking simple single-click deployments.",
                "Higher baseline cost on entry-level managed relational database instances.",
            ]
        elif pid == "render":
            advantages = [
                "Zero infrastructure management: automatic GitHub push triggers build, test, and release.",
                "Transparent, flat monthly billing without variable egress bandwidth surprises.",
                "Automated SSL certificates, health checks, and private service networking included.",
            ]
            disadvantages = [
                "Fewer worldwide data center regions (Oregon, Ohio, Frankfurt, Singapore) compared to hyperscalers.",
                "Not designed for complex multi-region active-active distributed topologies.",
            ]
        elif pid == "vercel":
            advantages = [
                "Native zero-configuration hosting with automated Server-Side Rendering (SSR) and edge caching.",
                "Instant preview URLs for every pull request and Git branch.",
                "Global Edge Network with sub-50ms worldwide asset delivery.",
            ]
            disadvantages = [
                "Serverless function execution caps (60s timeout on Pro) require external compute for long-running batch workers.",
                "Proprietary runtime features may introduce framework lock-in.",
            ]
        elif pid == "cloudflare":
            advantages = [
                "Zero data egress fees on R2 object storage completely eliminates surprise bandwidth bills.",
                "Ultra-fast V8 isolate cold starts (<5ms) across 300+ global edge locations.",
                "Integrated DDoS mitigation and web application firewall included.",
            ]
            disadvantages = [
                "Requires applications to be compatible with Web standards / V8 isolates or WebAssembly rather than raw Linux binaries.",
                "Limited CPU execution time per request on standard worker plans.",
            ]
        elif pid == "digitalocean":
            advantages = [
                "App Platform provides fast PaaS deployment directly from GitHub repositories.",
                "Predictable, flat monthly pricing starting at $5/month.",
                "Built-in PgBouncer connection pooling on managed PostgreSQL clusters.",
            ]
            disadvantages = [
                "Less granular IAM role permissions compared to AWS or Azure.",
                "Fewer specialized managed AI/analytics cloud services.",
            ]
        elif pid == "oracle":
            advantages = [
                "Always Free tier provides up to 4 Ampere A1 OCPUs, 24 GB RAM, and 20 GB database at $0 cost.",
                "10 TB of monthly outbound internet data transfer included free.",
                "Autonomous Database provides automated database tuning and indexing.",
            ]
            disadvantages = [
                "Cloud Console navigation has a steeper learning curve than developer-focused PaaS platforms.",
                "Community documentation and third-party tutorials are less abundant than AWS or GCP.",
            ]
        elif pid == "ibm":
            advantages = [
                "Code Engine provides serverless container deployment with scale-to-zero compute.",
                "Strong compliance, security isolation, and enterprise data privacy features.",
                "Integrated Cloudflare-powered Internet Services at the network edge.",
            ]
            disadvantages = [
                "Higher entry-level price for managed PostgreSQL compared to standard PaaS offerings.",
                "Smaller developer community ecosystem for hobby and startup projects.",
            ]

        # 4. Evidence vs Inference vs Assumption Matrix
        evidence_matrix = {
            "detected_facts": [
                f"Repository: {repo_profile.get('full_name', 'Submitted Repository')}",
                f"Primary Language: {lang}",
                f"Archetype: {archetype}",
                f"Frameworks: {', '.join(frameworks) if frameworks else 'Standard language library'}",
                f"Databases: {', '.join(databases) if databases else 'None identified in manifests'}",
                f"Containerization: {'Docker configuration present' if is_docker else 'Standard source code deployment'}",
            ],
            "ml_inferences": [
                f"Predicted Workload Type: {ml_prediction.get('predicted_workload_class', 'stateless_web_api') if ml_prediction else 'stateless_web_api'}",
                f"Model Suitability Score: {winner.dimension_scores.technical_compatibility}/100",
                f"Prediction Confidence: {int((ml_prediction.get('confidence', 0.88) if ml_prediction else 0.88) * 100)}%",
                f"Optimization Goal Applied: {winner.optimization_goal.replace('_', ' ').title()}",
            ],
            "operational_assumptions": [
                f"Estimated monthly traffic volume: 50,000 requests (baseline MVP assumption)",
                f"Database storage demand: 10 GB (moderate application data growth)",
                f"Hosting region: US-East / Multi-region edge",
                f"Assumes single-region deployment without high-availability cross-continent failover",
            ],
        }

        # 5. Formatted Alternatives
        formatted_alts = []
        for alt in alternatives:
            formatted_alts.append({
                "provider": alt.provider_id,
                "provider_name": alt.provider_name,
                "suitability_score": alt.composite_score,
                "estimated_monthly_cost_range": alt.formatted_cost_range,
                "deployment_complexity": alt.complexity_rating,
                "scalability": alt.scalability_rating,
                "primary_services": [s.get("service_name", "") for s in alt.services[:3]],
                "pros": [f"Scored {alt.dimension_scores.performance_suitability}/100 on performance"],
                "cons": [alt.key_tradeoff],
                "dimension_scores": asdict(alt.dimension_scores),
            })

        return {
            "recommended_provider": winner.provider_id,
            "recommended_provider_name": winner.provider_name,
            "badge": f"Top {winner.optimization_goal.replace('_', ' ').title()} Fit ({winner.composite_score:.1f}/100)",
            "composite_score": winner.composite_score,
            "deployment_complexity": winner.complexity_rating,
            "scalability": winner.scalability_rating,
            "estimated_monthly_cost": {
                "min": winner.monthly_cost_min,
                "max": winner.monthly_cost_max,
                "currency": "USD",
                "formatted_range": winner.formatted_cost_range,
            },
            "recommended_services": winner.services,
            "reasons": why_suitable,
            "influencing_repo_characteristics": influencing_factors,
            "advantages": advantages,
            "disadvantages": disadvantages,
            "key_tradeoff": winner.key_tradeoff,
            "alternatives": formatted_alts,
            "evidence_vs_inference_matrix": evidence_matrix,
            "assumptions": evidence_matrix["operational_assumptions"],
            "missing_workload_questions": [
                {
                    "id": "traffic",
                    "question": "What is your expected monthly visitor traffic?",
                    "options": ["Under 10,000 visitors (Development / MVP)", "10,000 - 100,000 visitors (Growing)", "Over 100,000 visitors (High Traffic)"],
                },
                {
                    "id": "database_size",
                    "question": "What is your estimated database storage requirement?",
                    "options": ["< 1 GB (Small application data)", "1 - 20 GB (Standard application)", "> 20 GB (Data-heavy / Media records)"],
                },
                {
                    "id": "optimization_priority",
                    "question": "What is your primary deployment priority?",
                    "options": ["Lowest Cost ($0-$15/mo)", "Balanced (Standard Production)", "High Scalability & Traffic", "Developer Simplicity", "Enterprise Security & Compliance"],
                },
            ],
        }


# Global singleton instance
recommendation_explainer = RecommendationExplainer()
