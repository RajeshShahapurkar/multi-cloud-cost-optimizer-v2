from app.services.cloud_catalogue import CLOUD_SERVICE_CATALOGUE, get_catalogue_services_for_category
from app.services.resource_scorer import (
    decompose_components,
    calculate_service_monthly_cost,
    score_service_candidate,
    generate_architecture_recommendations,
    DEFAULT_WORKLOAD,
)


def sample_fullstack_analysis():
    return {
        "repository": {"name": "shop-app", "primary_language": "TypeScript"},
        "detected_technologies": {
            "frameworks": ["Next.js", "React"],
            "databases": ["PostgreSQL", "Redis"],
            "libraries": ["Celery Task Queue"],
            "containerization": {"is_dockerized": True, "ports": ["3000"]},
        },
        "classification": {
            "archetype": "fullstack_ssr",
            "has_frontend": True,
            "has_backend": True,
        },
    }


def test_catalogue_contains_core_cloud_providers():
    assert "frontend" in CLOUD_SERVICE_CATALOGUE
    assert "backend" in CLOUD_SERVICE_CATALOGUE
    assert "database_sql" in CLOUD_SERVICE_CATALOGUE
    assert "storage" in CLOUD_SERVICE_CATALOGUE

    aws_backend = get_catalogue_services_for_category("backend", "aws")
    assert len(aws_backend) >= 1
    assert any(s["service_id"] == "aws_app_runner" for s in aws_backend)


def test_decompose_components_identifies_all_active_tiers():
    analysis = sample_fullstack_analysis()
    components = decompose_components(analysis)

    comp_ids = {c["id"] for c in components}
    assert "frontend" in comp_ids
    assert "backend" in comp_ids
    assert "database_sql" in comp_ids
    assert "cache" in comp_ids
    assert "queue" in comp_ids
    assert "storage" in comp_ids

    frontend_comp = next(c for c in components if c["id"] == "frontend")
    assert frontend_comp["status"] == "detected"
    assert frontend_comp["active"] is True


def test_calculate_service_monthly_cost_scales_with_workload():
    service = CLOUD_SERVICE_CATALOGUE["backend"][0]  # aws_app_runner
    cost_low = calculate_service_monthly_cost(service, {"backend_vcpu": 1, "backend_memory_gb": 2})
    cost_high = calculate_service_monthly_cost(service, {"backend_vcpu": 4, "backend_memory_gb": 8})

    assert cost_low >= 0.0
    assert cost_high > cost_low


def test_generate_architecture_recommendations_creates_multi_and_single_cloud():
    analysis = sample_fullstack_analysis()
    components = decompose_components(analysis)
    arch = generate_architecture_recommendations(components, DEFAULT_WORKLOAD)

    assert "multi_cloud" in arch["architectures"]
    assert "single_cloud_aws" in arch["architectures"]
    assert "single_cloud_azure" in arch["architectures"]
    assert "single_cloud_gcp" in arch["architectures"]

    multi = arch["architectures"]["multi_cloud"]
    assert multi["total_monthly_cost"] > 0
    assert len(multi["mapping"]) >= 4

    # Verify single cloud AWS only contains AWS services
    aws_arch = arch["architectures"]["single_cloud_aws"]
    assert all(m["selected_service"]["provider"] == "aws" for m in aws_arch["mapping"])

    # Verify topology diagram
    assert len(arch["diagram"]["nodes"]) >= 4
    assert len(arch["diagram"]["edges"]) >= 2
    assert any(e["from"] == "client" for e in arch["diagram"]["edges"])
