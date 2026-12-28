from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class ServiceCapability:
    category: str  # compute, database, storage, cdn, serverless, queue
    service_id: str
    service_name: str
    tier_or_sku: str
    description: str
    pricing_model: str  # "usage_based" | "fixed_monthly" | "free_tier_available"
    base_rate_usd_per_hour: float = 0.0
    storage_rate_usd_per_gb_mo: float = 0.0
    egress_rate_usd_per_gb: float = 0.0
    free_tier_allowance: str = ""
    is_compatible: bool = True
    compatibility_reason: str = ""


@dataclass
class ProviderEvaluationResult:
    provider_id: str
    provider_name: str
    status: str  # "evaluated" | "partially_evaluated" | "unavailable"
    services: list[dict[str, Any]] = field(default_factory=list)
    compatibility_evidence: list[str] = field(default_factory=list)
    unsupported_features: list[str] = field(default_factory=list)
    suitability_score: float = 0.0  # 0 to 100
    pricing_available: bool = False
    pricing_data_source: str = ""
    last_retrieved: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    error_message: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class BaseProviderAdapter(ABC):
    """
    Abstract Base Class for Multi-Cloud Provider Adapters.
    Every provider must independently report:
    - Evaluation status
    - Discovered compatible services
    - Concrete compatibility evidence grounded in workload requirements
    - Pricing availability & official data source
    - Unsupported or unavailable features
    """

    def __init__(self, provider_id: str, provider_name: str, pricing_source: str):
        self.provider_id = provider_id
        self.provider_name = provider_name
        self.pricing_source = pricing_source
        self.last_checked = datetime.now(timezone.utc).isoformat()

    @abstractmethod
    async def evaluate_workload(self, workload_profile: dict[str, Any]) -> ProviderEvaluationResult:
        """
        Evaluates the given workload profile against the provider's active catalog.
        Must not raise unhandled exceptions; return a ProviderEvaluationResult with status='unavailable' on critical failure.
        """
        pass

    @abstractmethod
    def get_supported_runtimes(self) -> set[str]:
        """Returns the set of natively supported languages/runtimes."""
        pass
