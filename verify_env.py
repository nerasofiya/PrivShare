"""
verify_env.py
P0-1 Verification Script: Confirms all PrivShare backend, NLP, and DB packages work locally.
"""
import sys


def check_environment() -> None:
    print(f"Python version: {sys.version.split()[0]}")

    import fastapi
    import uvicorn
    import pandas as pd
    import numpy as np
    import mysql.connector
    import spacy
    from presidio_analyzer import AnalyzerEngine
    from presidio_anonymizer import AnonymizerEngine

    print(f"[OK] FastAPI {fastapi.__version__} | Uvicorn {uvicorn.__version__}")
    print(f"[OK] Pandas {pd.__version__} | NumPy {np.__version__}")
    print(f"[OK] MySQL Connector {mysql.connector.__version__}")

    nlp = spacy.load("en_core_web_sm")
    print(f"[OK] spaCy {spacy.__version__} loaded model: {nlp.meta['name']}")

    analyzer = AnalyzerEngine()
    anonymizer = AnonymizerEngine()
    sample = "Patient Ali bin Ahmad called +60123456789."
    results = analyzer.analyze(text=sample, language="en")
    masked = anonymizer.anonymize(text=sample, analyzer_results=results)
    print(f"[OK] Presidio test output: {masked.text}")
    print("\nAll P0-1 local environment checks passed!")


if __name__ == "__main__":
    check_environment()
