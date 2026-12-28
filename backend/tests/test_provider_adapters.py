from __future__ import annotations

import pytest
from typing import Any
from app.providers.base import BaseProviderAdapter, ProviderEvaluationResult
from app.providers.registry import ProviderRegistry, provider_registry


@pytest.mark.anyio
async def test_provider_registry_contains_nine_clouds():
    providers = provider_registry.list_supported_providers()
    expected = {"aws", "azure", "gcp", "oracle", "ibm", "digitalocean", "cloudflare", "render", "vercel"}
    assert set(providers) == expected


@pytest.mark.anyio
async def test_evaluate_all_returns_independent_reports():
    workload = {
        "archetype": "api_backend",
        "primary_language": "Python",
        "frameworks": ["FastAPI"],
        "databases": ["PostgreSQL", "Redis"],
        "is_containerized": True,
        "has_backend": True,
        "has_frontend": False,
    }

    results = await provider_registry.evaluate_all(workload)
    assert len(results) == 9

    for provider_id, res in results.items():
        assert isinstance(res, ProviderEvaluationResult)
        assert res.provider_id == provider_id
        assert res.status in ("evaluated", "partially_evaluated", "unavailable")
        assert len(res.pricing_data_source) > 0
        assert len(res.last_retrieved) > 0
        assert res.pricing_available is True or res.status == "unavailable"

        if res.status == "evaluated":
            assert len(res.services) > 0
            assert len(res.compatibility_evidence) > 0


@pytest.mark.anyio
async def test_vercel_and_cloudflare_workload_constraints():
    # Dockerized background task queue workload
    workload = {
        "archetype": "containerized_service",
        "primary_language": "Python",
        "frameworks": ["Celery"],
        "is_containerized": True,
        "has_backend": True,
        "has_frontend": False,
        "has_background_workers": True,
    }

    results = await provider_registry.evaluate_all(workload)

    # Cloudflare should note unsupported docker container execution
    cf = results["cloudflare"]
    assert any("docker" in item.lower() for item in cf.unsupported_features)

    # Vercel should note unsupported long-running container workers
    vercel = results["vercel"]
    assert any("docker" in item.lower() or "background" in item.lower() for item in vercel.unsupported_features)


@pytest.mark.anyio
async def test_graceful_partial_failure_handling():
    registry = ProviderRegistry()

    # Define a simulated broken adapter that crashes
    class BrokenProviderAdapter(BaseProviderAdapter):
        def __init__(self):
            super().__init__(
                provider_id="failing_cloud",
                provider_name="Failing Cloud Provider",
                pricing_source="Mock broken URL",
            )

        def get_supported_runtimes(self) -> set[str]:
            return {"python"}

        async def evaluate_workload(self, workload_profile: dict[str, Any]) -> ProviderEvaluationResult:
            raise ConnectionError("Simulated provider upstream network timeout or 503 error")

    registry.register_adapter(BrokenProviderAdapter())

    workload = {
        "archetype": "general_application",
        "primary_language": "Python",
        "is_containerized": False,
        "has_backend": True,
    }

    results = await registry.evaluate_all(workload)

    # Broken provider must be handled gracefully without crashing evaluate_all
    assert "failing_cloud" in results
    failed_res = results["failing_cloud"]
    assert failed_res.status == "unavailable"
    assert "Simulated provider upstream network timeout" in (failed_res.error_message or "")

    # The other standard providers must still succeed
    assert results["aws"].status == "evaluated"
    assert results["gcp"].status == "evaluated"
    assert len(results["aws"].services) > 0
