from __future__ import annotations

from typing import Any
from app.services.cloud_catalogue import CLOUD_SERVICE_CATALOGUE, get_catalogue_services_for_category

DEFAULT_WORKLOAD = {
    "monthly_requests": 100000,
    "active_hours_per_month": 730,
    "backend_vcpu": 1,
    "backend_memory_gb": 2.0,
    "database_storage_gb": 10.0,
    "object_storage_gb": 20.0,
    "cache_memory_gb": 1.0,
    "monthly_active_users": 2000,
}


def decompose_components(analysis: dict[str, Any]) -> list[dict[str, Any]]:
    """
    Decomposes the analyzed repository into distinct, addressable cloud application components.
    Clearly distinguishes detected components from inferred or optional ones.
    """
    tech = analysis.get("detected_technologies", {})
    classification = analysis.get("classification", {})

    frameworks = tech.get("frameworks", [])
    databases = tech.get("databases", [])
    has_docker = tech.get("containerization", {}).get("is_dockerized", False)

    is_nextjs = any("next.js" in f.lower() for f in frameworks)
    has_frontend = classification.get("has_frontend", False) or is_nextjs
    has_backend = classification.get("has_backend", False) or has_docker
    has_sql = any(any(k in d.lower() for k in ("postgres", "mysql", "prisma", "sqlalchemy")) for d in databases)
    has_nosql = any("mongo" in d.lower() for d in databases)
    has_cache = any("redis" in d.lower() for d in databases)
    has_queue = any(any(k in l.lower() for k in ("celery", "rabbitmq", "sqs")) for l in tech.get("libraries", []))

    components = []

    # 1. Frontend Web Component
    components.append({
        "id": "frontend",
        "name": "Web Frontend / Client UI",
        "category": "frontend",
        "status": "detected" if has_frontend else "optional",
        "active": has_frontend,
        "description": f"Client web interface ({', '.join(frameworks[:2]) if frameworks else 'Static HTML/JS'}).",
        "detected_tech": [f for f in frameworks if f.lower() in ("next.js", "react", "vue.js", "angular", "svelte")],
    })

    # 2. Backend API Component
    components.append({
        "id": "backend",
        "name": "Core Application API / Compute",
        "category": "backend",
        "status": "detected" if has_backend else "optional",
        "active": has_backend,
        "description": "Server runtime processing HTTP/REST requests, business logic, and database operations.",
        "detected_tech": [f for f in frameworks if f.lower() in ("fastapi", "django", "flask", "express", "spring boot", "gin", "next.js")],
    })

    # 3. Relational Database Component
    components.append({
        "id": "database_sql",
        "name": "Relational SQL Database",
        "category": "database_sql",
        "status": "detected" if has_sql else ("inferred" if has_backend and not has_nosql else "optional"),
        "active": has_sql or (has_backend and not has_nosql),
        "description": "Primary transactional storage for structured tables, relations, and user records.",
        "detected_tech": [d for d in databases if any(k in d.lower() for k in ("postgres", "mysql", "prisma", "sqlalchemy"))],
    })

    # 4. NoSQL Document Database
    if has_nosql:
        components.append({
            "id": "database_nosql",
            "name": "Document NoSQL Database",
            "category": "database_nosql",
            "status": "detected",
            "active": True,
            "description": "High-throughput JSON document or key-value storage.",
            "detected_tech": [d for d in databases if "mongo" in d.lower()],
        })

    # 5. Object Storage Component
    components.append({
        "id": "storage",
        "name": "Object Storage (Files & Assets)",
        "category": "storage",
        "status": "inferred",
        "active": True,
        "description": "Cloud object bucket for user file uploads, media storage, exports, and document persistence.",
        "detected_tech": ["S3/GCS API Compatible"],
    })

    # 6. In-Memory Cache Component
    components.append({
        "id": "cache",
        "name": "In-Memory Cache & Session Store",
        "category": "cache",
        "status": "detected" if has_cache else "optional",
        "active": has_cache,
        "description": "Low-latency memory store for session management, API rate limiting, and frequent query caching.",
        "detected_tech": ["Redis"] if has_cache else [],
    })

    # 7. Background Queue / Messaging
    components.append({
        "id": "queue",
        "name": "Asynchronous Task Queue & Pub/Sub",
        "category": "queue",
        "status": "detected" if has_queue else "optional",
        "active": has_queue,
        "description": "Message broker for background processing, email dispatching, and asynchronous workflows.",
        "detected_tech": ["Celery / RabbitMQ"] if has_queue else [],
    })

    # 8. Authentication & Identity Component
    components.append({
        "id": "auth",
        "name": "Authentication & Identity Management",
        "category": "auth",
        "status": "inferred",
        "active": True,
        "description": "User login, session issuance, JWT token signing, and role-based access control.",
        "detected_tech": ["JWT / OAuth2"],
    })

    return components


def calculate_service_monthly_cost(service: dict[str, Any], workload: dict[str, Any]) -> float:
    """Computes transparent estimated monthly cost based on workload parameters."""
    category = service["category"]
    base = float(service.get("base_monthly_cost", 0.0))

    if category == "frontend":
        reqs = float(workload.get("monthly_requests", 100000))
        cost_per_m = float(service.get("cost_per_million_requests", 0.0))
        bw_cost = float(service.get("bandwidth_cost_per_gb", 0.15))
        # Estimate ~50 GB bandwidth for 100k requests
        bw_gb = max(5.0, reqs * 0.0005)
        return round(base + (reqs / 1000000.0) * cost_per_m + bw_gb * bw_cost, 2)

    elif category == "backend":
        hours = float(workload.get("active_hours_per_month", 730))
        vcpu = float(workload.get("backend_vcpu", 1))
        mem = float(workload.get("backend_memory_gb", 2.0))
        vcpu_rate = float(service.get("cost_per_vcpu_hour", 0.04))
        mem_rate = float(service.get("cost_per_gb_hour", 0.005))
        # Serverless containers scale down during low traffic (assumed 50% active duty cycle for standard tier)
        duty_cycle = 0.5 if "serverless" in service.get("pricing_model", "") else 1.0
        return round(base + (hours * duty_cycle * (vcpu * vcpu_rate + mem * mem_rate)), 2)

    elif category in ("database_sql", "database_nosql"):
        storage = float(workload.get("database_storage_gb", 10.0))
        storage_rate = float(service.get("storage_cost_per_gb_month", 0.15))
        return round(base + storage * storage_rate, 2)

    elif category == "storage":
        storage_gb = float(workload.get("object_storage_gb", 20.0))
        storage_rate = float(service.get("storage_cost_per_gb_month", 0.023))
        return round(base + storage_gb * storage_rate, 2)

    elif category == "cache":
        return round(base, 2)

    elif category == "queue":
        return round(base, 2)

    elif category == "auth":
        mau = float(workload.get("monthly_active_users", 2000))
        # Most services include 50k MAU free
        return 0.0 if mau <= 50000 else round((mau - 50000) * 0.0055, 2)

    return round(base, 2)


def score_service_candidate(service: dict[str, Any], component: dict[str, Any], workload: dict[str, Any]) -> dict[str, Any]:
    """Scores candidate cloud service across 5 transparent criteria (0-100)."""
    # 1. Operational Simplicity (Low complexity = 95, Medium = 80, High = 65)
    complexity_map = {"low": 95.0, "medium": 80.0, "high": 65.0}
    simplicity_score = complexity_map.get(service.get("operational_complexity", "medium"), 80.0)

    # 2. Scalability (High = 95, Medium = 80, Low = 60)
    scalability_map = {"high": 95.0, "medium": 80.0, "low": 60.0}
    scalability_score = scalability_map.get(service.get("scalability", "high"), 90.0)

    # 3. Lock-in Resistance (Low risk = 95, Medium = 80, High = 55)
    lockin_map = {"low": 95.0, "medium": 80.0, "high": 55.0}
    lockin_score = lockin_map.get(service.get("lock_in_risk", "low"), 90.0)

    # 4. Cost Efficiency
    monthly_cost = calculate_service_monthly_cost(service, workload)
    if monthly_cost == 0.0:
        cost_score = 98.0
    elif monthly_cost < 10.0:
        cost_score = 92.0
    elif monthly_cost < 25.0:
        cost_score = 85.0
    elif monthly_cost < 60.0:
        cost_score = 75.0
    else:
        cost_score = 65.0

    # 5. Technology Compatibility
    compatibility_score = 92.0
    # Next.js has native affinity for Vercel
    if component["id"] == "frontend" and any("next.js" in t.lower() for t in component.get("detected_tech", [])):
        if service["service_id"] == "vercel_frontend":
            compatibility_score = 99.0
    # Containers have high affinity for Cloud Run / Container Apps
    if component["id"] == "backend" and service["service_id"] in ("gcp_cloud_run", "aws_app_runner"):
        compatibility_score = 96.0

    # Weighted Composite Score: Compatibility 30%, Cost 25%, Simplicity 20%, Scalability 15%, Lock-in 10%
    composite = (
        compatibility_score * 0.30
        + cost_score * 0.25
        + simplicity_score * 0.20
        + scalability_score * 0.15
        + lockin_score * 0.10
    )

    return {
        "service_id": service["service_id"],
        "service_name": service["service_name"],
        "provider": service["provider"],
        "category": service["category"],
        "monthly_cost_estimate": monthly_cost,
        "composite_score": round(composite, 1),
        "scores": {
            "compatibility": compatibility_score,
            "cost_efficiency": cost_score,
            "operational_simplicity": simplicity_score,
            "scalability": scalability_score,
            "lock_in_resistance": lockin_score,
        },
        "operational_complexity": service.get("operational_complexity", "medium"),
        "scalability": service.get("scalability", "high"),
        "capabilities": service.get("capabilities", []),
        "key_tradeoff": service.get("key_tradeoff", ""),
    }


def generate_architecture_recommendations(
    components: list[dict[str, Any]],
    workload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Generates multi-cloud and single-cloud architecture recommendations for active components.
    Produces visual diagram topology nodes and connections.
    """
    effective_workload = dict(DEFAULT_WORKLOAD)
    if workload:
        effective_workload.update({k: v for k, v in workload.items() if v is not None})

    active_components = [c for c in components if c.get("active", True)]

    # 1. Map and score candidate services for each component
    component_options: dict[str, list[dict[str, Any]]] = {}
    for comp in active_components:
        candidates = get_catalogue_services_for_category(comp["category"])
        scored = [score_service_candidate(s, comp, effective_workload) for s in candidates]
        scored.sort(key=lambda x: x["composite_score"], reverse=True)
        component_options[comp["id"]] = scored

    # 2. Build Multi-Cloud (Best-of-Breed)
    multi_cloud_mapping = []
    multi_cloud_total = 0.0
    for comp in active_components:
        opts = component_options.get(comp["id"], [])
        if opts:
            best = opts[0]
            multi_cloud_total += best["monthly_cost_estimate"]
            multi_cloud_mapping.append({
                "component_id": comp["id"],
                "component_name": comp["name"],
                "category": comp["category"],
                "status": comp.get("status", "detected"),
                "selected_service": best,
                "alternatives": opts[1:4],
                "rationale": f"Selected {best['service_name']} for highest composite score ({best['composite_score']}/100) combining {best['operational_complexity']} complexity and ~${best['monthly_cost_estimate']:.2f}/mo estimated cost.",
            })

    # 3. Build Single-Cloud options (AWS, Azure, GCP)
    single_clouds: dict[str, Any] = {}
    for provider, title in [
        ("aws", "Amazon Web Services (Single-Cloud AWS)"),
        ("azure", "Microsoft Azure (Single-Cloud Azure)"),
        ("gcp", "Google Cloud Platform (Single-Cloud GCP)"),
    ]:
        p_mapping = []
        p_total = 0.0
        for comp in active_components:
            opts = component_options.get(comp["id"], [])
            provider_opts = [o for o in opts if o["provider"] == provider]
            if provider_opts:
                best = provider_opts[0]
                p_total += best["monthly_cost_estimate"]
                p_mapping.append({
                    "component_id": comp["id"],
                    "component_name": comp["name"],
                    "category": comp["category"],
                    "status": comp.get("status", "detected"),
                    "selected_service": best,
                    "alternatives": provider_opts[1:],
                    "rationale": f"Selected {best['service_name']} as best native {provider.upper()} service for this component.",
                })
        single_clouds[provider] = {
            "provider": provider,
            "title": title,
            "total_monthly_cost": round(p_total, 2),
            "currency": "USD",
            "mapping": p_mapping,
            "trade_offs": {
                "pros": [f"Unified {provider.upper()} billing, identity (IAM), and centralized monitoring.", "Zero cross-cloud egress transfer between application layers.", "Simplified compliance boundary within a single cloud provider."],
                "cons": [f"Full vendor lock-in to {provider.upper()} ecosystem.", "Some components may not be best-of-breed compared to specialized platforms."],
            },
        }

    # 4. Generate Visual Architecture Topology Data
    diagram_nodes = []
    diagram_edges = []

    # Node: Ingress / Client
    diagram_nodes.append({"id": "client", "label": "User Requests", "category": "client", "tier": "client"})

    for item in multi_cloud_mapping:
        cid = item["component_id"]
        srv = item["selected_service"]
        diagram_nodes.append({
            "id": cid,
            "label": item["component_name"],
            "service_name": srv["service_name"],
            "provider": srv["provider"],
            "category": item["category"],
            "monthly_cost": srv["monthly_cost_estimate"],
            "status": item["status"],
        })

    # Logical connections between application tiers
    if any(c["component_id"] == "frontend" for c in multi_cloud_mapping):
        diagram_edges.append({"from": "client", "to": "frontend", "label": "HTTPS Traffic"})
        if any(c["component_id"] == "backend" for c in multi_cloud_mapping):
            diagram_edges.append({"from": "frontend", "to": "backend", "label": "API Calls"})
    elif any(c["component_id"] == "backend" for c in multi_cloud_mapping):
        diagram_edges.append({"from": "client", "to": "backend", "label": "Direct API"})

    if any(c["component_id"] == "backend" for c in multi_cloud_mapping):
        if any(c["component_id"] == "database_sql" for c in multi_cloud_mapping):
            diagram_edges.append({"from": "backend", "to": "database_sql", "label": "SQL Queries"})
        if any(c["component_id"] == "database_nosql" for c in multi_cloud_mapping):
            diagram_edges.append({"from": "backend", "to": "database_nosql", "label": "Documents"})
        if any(c["component_id"] == "storage" for c in multi_cloud_mapping):
            diagram_edges.append({"from": "backend", "to": "storage", "label": "Blob I/O"})
        if any(c["component_id"] == "cache" for c in multi_cloud_mapping):
            diagram_edges.append({"from": "backend", "to": "cache", "label": "Redis Read/Write"})
        if any(c["component_id"] == "queue" for c in multi_cloud_mapping):
            diagram_edges.append({"from": "backend", "to": "queue", "label": "Publish Tasks"})

    return {
        "workload_assumptions": effective_workload,
        "architectures": {
            "multi_cloud": {
                "title": "Best-of-Breed Multi-Cloud Architecture",
                "description": "Selects the highest-performing, most cost-effective cloud service for each individual tier.",
                "total_monthly_cost": round(multi_cloud_total, 2),
                "currency": "USD",
                "mapping": multi_cloud_mapping,
                "trade_offs": {
                    "pros": ["Maximum developer productivity and optimal runtime fit for every layer.", "Eliminates single-vendor dependency and avoids monolithic cloud lock-in.", "Often achieves the lowest monthly cost by leveraging generous free starter tiers."],
                    "cons": ["Multiple cloud accounts and separate billing invoices.", "Minor inter-cloud network latency for data transit between distinct providers."],
                },
            },
            "single_cloud_aws": single_clouds["aws"],
            "single_cloud_azure": single_clouds["azure"],
            "single_cloud_gcp": single_clouds["gcp"],
        },
        "diagram": {
            "nodes": diagram_nodes,
            "edges": diagram_edges,
        },
    }
