from collections import defaultdict
from statistics import mean


def detect_cost_anomalies(period_costs, threshold_pct=30.0, minimum_baseline=3):
    groups = defaultdict(list)
    for row in period_costs:
        groups[(row["provider"], row["currency"])].append(row)
    findings = []
    for (provider, currency), rows in groups.items():
        rows.sort(key=lambda x: x["period"])
        if len(rows) < minimum_baseline + 1:
            continue
        baseline = [float(x["cost"]) for x in rows[:-1]]
        current = float(rows[-1]["cost"])
        avg = mean(baseline)
        if avg > 0:
            increase = (current - avg) / avg * 100
            if increase >= threshold_pct:
                findings.append({
                    "provider": provider, "currency": currency, "period": rows[-1]["period"],
                    "current_cost": current, "baseline_average": round(avg, 2),
                    "increase_pct": round(increase, 2), "category": "cost_spike", "severity": "high",
                })
    return findings


def build_cost_summary(records):
    """Aggregate normalized billing rows without combining currencies."""
    totals = defaultdict(float)
    by_service = defaultdict(float)
    by_region = defaultdict(float)
    by_month = defaultdict(float)
    by_resource = defaultdict(float)

    for row in records:
        currency = row["currency"]
        cost = float(row["cost"])
        totals[currency] += cost
        by_service[(row["service_name"], currency)] += cost

        region = row.get("region") or "Unspecified"
        by_region[(region, currency)] += cost

        month = row["usage_start"][:7]
        by_month[(month, currency)] += cost

        resource_id = row.get("resource_id")
        if resource_id:
            key = (resource_id, row["service_name"], currency)
            by_resource[key] += cost

    return {
        "total_cost_by_currency": {k: round(v, 2) for k, v in sorted(totals.items())},
        "service_costs": [
            {"service_name": k[0], "currency": k[1], "cost": round(v, 2)}
            for k, v in sorted(by_service.items(), key=lambda item: item[1], reverse=True)
        ],
        "region_costs": [
            {"region": k[0], "currency": k[1], "cost": round(v, 2)}
            for k, v in sorted(by_region.items(), key=lambda item: item[1], reverse=True)
        ],
        "monthly_trend": [
            {"month": k[0], "currency": k[1], "cost": round(v, 2)}
            for k, v in sorted(by_month.items())
        ],
        "top_resources": [
            {"resource_id": k[0], "service_name": k[1], "currency": k[2], "cost": round(v, 2)}
            for k, v in sorted(by_resource.items(), key=lambda item: item[1], reverse=True)[:20]
        ],
        "currency_note": "Totals are kept separate by currency. No FX conversion is applied."
    }
