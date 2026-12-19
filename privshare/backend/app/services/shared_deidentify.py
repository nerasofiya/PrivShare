from __future__ import annotations

import hashlib
import hmac
import re
from datetime import timedelta
from typing import Any

import pandas as pd
from presidio_analyzer import AnalyzerEngine
from presidio_analyzer.nlp_engine import NlpEngineProvider
from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import OperatorConfig

from app.recognizers.malaysia_entities import build_malaysian_recognizers
from app.recognizers.mykad import MyKadRecognizer

ENTITY_TAGS = {
    "MY_MYKAD": "[MYKAD]",
    "MY_PHONE": "[PHONE]",
    "MY_POSTCODE": "[POSTCODE]",
    "MY_PERSON_NAME": "[NAME]",
    "MY_MRN": "[MRN]",
    "PERSON": "[NAME]",
    "PHONE_NUMBER": "[PHONE]",
}


class SharedDeidentifier:
    def __init__(self, hmac_secret: str) -> None:
        self.hmac_secret = hmac_secret.encode("utf-8")
        provider = NlpEngineProvider(nlp_configuration={
            "nlp_engine_name": "spacy",
            "models": [{"lang_code": "en", "model_name": "en_core_web_lg"}],
        })
        self.analyzer = AnalyzerEngine(nlp_engine=provider.create_engine())
        self.analyzer.registry.add_recognizer(MyKadRecognizer())
        for rec in build_malaysian_recognizers():
            self.analyzer.registry.add_recognizer(rec)
        self.anonymizer = AnonymizerEngine()

    def token(self, value: str) -> str:
        digest = hmac.new(self.hmac_secret, value.strip().encode("utf-8"), hashlib.sha256).hexdigest()
        return f"TOK_{digest[:12]}"

    def scrub_text(self, text: str, extra_names: set[str] | None = None) -> str:
        if not text:
            return text
        results = self.analyzer.analyze(text=text, language="en")
        operators = {
            ent: OperatorConfig("replace", {"new_value": tag})
            for ent, tag in ENTITY_TAGS.items()
        }
        out = self.anonymizer.anonymize(text=text, analyzer_results=results, operators=operators).text
        for name in extra_names or set():
            if len(name) >= 3:
                out = re.sub(rf"\b{re.escape(name)}\b", "[NAME]", out, flags=re.IGNORECASE)
        return out

    def deidentify_dataframe(
        self,
        df: pd.DataFrame,
        column_actions: dict[str, str],
        date_shift_days_by_patient: dict[str, int] | None = None,
        patient_id_col: str = "patient_id",
        note_cols: list[str] | None = None,
    ) -> pd.DataFrame:
        out = df.copy()
        note_set = set(note_cols or [])
        discovered_names: set[str] = set()

        for col in note_set:
            if col in out.columns:
                for val in out[col].dropna().astype(str):
                    for res in self.analyzer.analyze(text=val, language="en"):
                        if res.entity_type in {"PERSON", "MY_PERSON_NAME"}:
                            discovered_names.add(val[res.start:res.end])

        for col, action in column_actions.items():
            if col not in out.columns:
                continue
            if action == "redact":
                out[col] = "[REDACTED]"
            elif action == "mask":
                out[col] = out[col].fillna("").astype(str).apply(lambda v: self.scrub_text(v, discovered_names))
            elif action == "hash":
                out[col] = out[col].fillna("").astype(str).apply(lambda v: self.token(v) if v else "")
            elif action == "date_shift":
                dates = pd.to_datetime(out[col], errors="coerce")
                shifts = (
                    out[patient_id_col].astype(str).map(date_shift_days_by_patient or {}).fillna(0).astype(int)
                    if patient_id_col in out.columns
                    else pd.Series(0, index=out.index)
                )
                out[col] = [
                    (d + timedelta(days=int(s))).date().isoformat() if pd.notna(d) else v
                    for d, s, v in zip(dates, shifts, out[col])
                ]

        for col in note_set:
            if col in out.columns and column_actions.get(col) != "redact":
                out[col] = out[col].fillna("").astype(str).apply(lambda v: self.scrub_text(v, discovered_names))

        return out
