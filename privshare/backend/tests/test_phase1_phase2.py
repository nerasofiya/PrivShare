import io
import pandas as pd
from app.recognizers.mykad import parse_mykad
from app.services.malaysian_profiler import profile_dataframe
from app.services.session_store import InMemorySessionStore


def test_mykad_validation_and_parsing():
    parsed = parse_mykad("990102-10-5678")
    assert parsed is not None
    assert parsed.state_code == "10"
    assert parsed.gender == "M"
    assert parse_mykad("991302-10-5678") is None  # invalid month
    assert parse_mykad("990102-99-5678") is None  # invalid state


def test_profiler_classifies_direct_and_quasi():
    df = pd.DataFrame({
        "full_name": ["Ahmad bin Ali"],
        "mykad": ["990102-10-5678"],
        "postcode": ["40000"],
        "diagnosis": ["Asthma"],
    })
    prof = {r["column"]: r["suggested_class"] for r in profile_dataframe(df)}
    assert prof["full_name"] == "red"
    assert prof["mykad"] == "red"
    assert prof["postcode"] == "yellow"
    assert prof["diagnosis"] == "green"


def test_session_store_ttl_purge():
    store = InMemorySessionStore(ttl_seconds=0)
    rec = store.create(pd.DataFrame({"a": [1]}), "sample.csv")
    assert store.get(rec.session_id) is None
