from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from app.providers.base import BaseProviderAdapter, ProviderEvaluationResult
from app.providers.aws import AWSProviderAdapter
from app.providers.azure import AzureProviderAdapter
from app.providers.gcp import GCPProviderAdapter
from app.providers.oracle import OracleProviderAdapter
from app.providers.ibm import IBMProviderAdapter
from app.providers.digitalocean import DigitalOceanProviderAdapter
from app.providers.cloudflare import CloudflareProviderAdapter
from app.providers.render import RenderProviderAdapter
from app.providers.vercel import VercelProviderAdapter

logger = logging.getLogger(__name__)


class ProviderRegistry:
    """
    Central Multi-Cloud Provider Registry & Discovery Engine.
    Coordinates evaluations across all 9 supported cloud platforms:
    - AWS, Azure, GCP, Oracle, IBM, DigitalOcean, Cloudflare, Render, Vercel
    Guarantees Graceful Partial Evaluation: an unavailable or failing provider
    never fails the overall recommendation process.
    """

    def __init__(self):
        self._adapters: dict[str, BaseProviderAdapter] = {}
        self._register_default_adapters()

    def _register_default_adapters(self) -> None:
        adapters = [
            AWSProviderAdapter(),
            AzureProviderAdapter(),
            GCPProviderAdapter(),
            OracleProviderAdapter(),
            IBMProviderAdapter(),
            DigitalOceanProviderAdapter(),
            CloudflareProviderAdapter(),
            RenderProviderAdapter(),
            VercelProviderAdapter(),
        ]
        for adapter in adapters:
            self._adapters[adapter.provider_id] = adapter

    def register_adapter(self, adapter: BaseProviderAdapter) -> None:
        self._adapters[adapter.provider_id] = adapter

    def get_adapter(self, provider_id: str) -> BaseProviderAdapter | None:
        return self._adapters.get(provider_id.lower())

    def list_supported_providers(self) -> list[str]:
        return list(self._adapters.keys())

    async def evaluate_provider_safely(
        self, adapter: BaseProviderAdapter, workload_profile: dict[str, Any]
    ) -> ProviderEvaluationResult:
        """Safely evaluates a single provider adapter with error containment and timeouts."""
        try:
            # 6.0s timeout per provider evaluation
            result = await asyncio.wait_for(adapter.evaluate_workload(workload_profile), timeout=6.0)
            return result
        except asyncio.TimeoutError:
            logger.warning("Provider evaluation timed out for: %s", adapter.provider_id)
            return ProviderEvaluationResult(
                provider_id=adapter.provider_id,
                provider_name=adapter.provider_name,
                status="unavailable",
                pricing_available=False,
                pricing_data_source=adapter.pricing_source,
                last_retrieved=datetime.now(timezone.utc).isoformat(),
                error_message="Provider evaluation timed out after 6.0 seconds.",
            )
        except Exception as exc:
            logger.exception("Error evaluating provider %s: %s", adapter.provider_id, exc)
            return ProviderEvaluationResult(
                provider_id=adapter.provider_id,
                provider_name=adapter.provider_name,
                status="unavailable",
                pricing_available=False,
                pricing_data_source=adapter.pricing_source,
                last_retrieved=datetime.now(timezone.utc).isoformat(),
                error_message=f"Evaluation failed: {str(exc)}",
            )

    async def evaluate_all(self, workload_profile: dict[str, Any]) -> dict[str, ProviderEvaluationResult]:
        """
        Concurrently evaluates all 9 providers.
        Guarantees that individual adapter failures never fail the overall process.
        """
        tasks = [
            self.evaluate_provider_safely(adapter, workload_profile)
            for adapter in self._adapters.values()
        ]
        results = await asyncio.gather(*tasks, return_exceptions=False)

        eval_map: dict[str, ProviderEvaluationResult] = {}
        for res in results:
            eval_map[res.provider_id] = res

        return eval_map


# Global singleton instance
provider_registry = ProviderRegistry()
