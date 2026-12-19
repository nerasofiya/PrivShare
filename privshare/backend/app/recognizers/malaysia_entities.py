from __future__ import annotations

from presidio_analyzer import Pattern, PatternRecognizer


def build_malaysian_recognizers() -> list[PatternRecognizer]:
    phone = PatternRecognizer(
        supported_entity="MY_PHONE",
        name="MalaysiaPhoneRecognizer",
        patterns=[
            Pattern("MY_MOBILE", r"\b(?:\+?60|0)1[0-9]-?\d{7,8}\b", 0.85),
            Pattern("MY_LANDLINE", r"\b0[2-9]-?\d{7,8}\b", 0.75),
        ],
    )
    postcode = PatternRecognizer(
        supported_entity="MY_POSTCODE",
        name="MalaysiaPostcodeRecognizer",
        context=["poskod", "postcode", "address", "alamat", "kuala lumpur", "selangor", "johor", "penang", "perak"],
        patterns=[Pattern("MY_POSTCODE_5", r"\b\d{5}\b", 0.7)],
    )
    names = PatternRecognizer(
        supported_entity="MY_PERSON_NAME",
        name="MalaysiaNameRecognizer",
        patterns=[
            Pattern("MY_MALAY_NAME", r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2}\s+(?:bin|binti)\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?\b", 0.9),
            Pattern("MY_INDIAN_NAME", r"\b[A-Z][a-z]+\s+(?:a/l|a/p)\s+[A-Z][a-z]+\b", 0.9),
        ],
    )
    mrn = PatternRecognizer(
        supported_entity="MY_MRN",
        name="MalaysiaMRNRecognizer",
        context=["mrn", "medical record", "patient id"],
        patterns=[Pattern("MRN_CODE", r"\bMRN[-_]?\d{5,9}\b", 0.85)],
    )
    return [phone, postcode, names, mrn]
