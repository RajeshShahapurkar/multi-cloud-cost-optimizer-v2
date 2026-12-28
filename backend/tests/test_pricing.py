from pathlib import Path
from app.parsers.pricing import parse_pricing

ROOT=Path(__file__).resolve().parents[2]
SAMPLES=ROOT/"sample-data"

def test_provider_pricing_samples_parse():
    for provider,filename,region,expected_count in [
        ("aws","aws_pricing_synthetic.csv","us-east-1",2),
        ("azure","azure_pricing_synthetic.csv","eastus",1),
        ("gcp","gcp_pricing_synthetic.csv","us-central1",1),
    ]:
        rows,errors=parse_pricing((SAMPLES/filename).read_bytes(),provider)
        assert len(rows)==expected_count
        assert not errors
        assert all(row["provider"]==provider for row in rows)
        assert all(row["region"]==region for row in rows)
        assert all(row["currency"]=="USD" for row in rows)
        assert all(row["vcpu"] in (2,4) for row in rows)

def test_pricing_rejects_negative_rates():
    csv=b"region,instance_type,vcpu,memory_gb,compute_hourly_cost,storage_gb_month_cost,currency,pricing_date\nus-east-1,tiny,2,8,-0.1,0.1,USD,2026-10-01\n"
    rows,errors=parse_pricing(csv,"aws")
    assert rows==[]
    assert errors[0]["error"].startswith("Compute and storage rates")

def test_pricing_rejects_non_finite_numeric_values():
    csv=b"region,instance_type,vcpu,memory_gb,compute_hourly_cost,storage_gb_month_cost,currency,pricing_date\nus-east-1,tiny,2,8,NaN,0.1,USD,2026-10-01\n"
    rows,errors=parse_pricing(csv,"aws")
    assert rows==[]
    assert errors[0]["error"].startswith("Compute and storage rates")
