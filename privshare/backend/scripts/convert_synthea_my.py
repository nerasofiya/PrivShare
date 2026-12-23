import random
import re
from datetime import datetime
import pandas as pd

# Point these to your Synthea output folder
PATIENTS_CSV = r"C:\dev\synthea\output\csv\patients.csv"
CONDITIONS_CSV = r"C:\dev\synthea\output\csv\conditions.csv"
OUTPUT_CSV = r"C:\dev\PrivShare\privshare\backend\synthea_my_200.csv"

# Common Malaysian state PB codes and matching sample postcodes
STATE_INFO = {
    "01": ("Johor", ["80000", "81100", "81200"]),
    "07": ("Penang", ["10000", "11600", "11900"]),
    "10": ("Selangor", ["40000", "43000", "46000", "68000"]),
    "14": ("Kuala Lumpur", ["50000", "50450", "53100", "56000"]),
}

DIAGNOSIS_MAP = {
    "major depression": "F33",
    "recurrent depression": "F33",
    "depression": "F32",
    "depressive": "F32",
    "anxiety": "F41",
    "panic": "F41",
}

ALLOWED_DIAGNOSES = ["F32", "F33", "F41", "OTHER"]


def make_malaysian_nric(birthdate_str: str, gender: str, pb_code: str) -> str:
    dt = datetime.strptime(birthdate_str, "%Y-%m-%d")
    yymmdd = dt.strftime("%y%m%d")
    mid = f"{random.randint(0, 999):03d}"
    # Odd = Male, Even = Female
    last_digit = (
        random.choice([1, 3, 5, 7, 9])
        if gender == "M"
        else random.choice([0, 2, 4, 6, 8])
    )
    return f"{yymmdd}-{pb_code}-{mid}{last_digit}"


def make_my_phone() -> str:
    prefix = random.choice(["012", "013", "014", "016", "017", "018", "019"])
    return f"{prefix}-{random.randint(1000000, 9999999)}"


def map_diagnosis(desc: str) -> str:
    low = str(desc).lower()
    for key, code in DIAGNOSIS_MAP.items():
        if key in low:
            return code
    # Fallback to a random allowed code for synthetic l-diversity/DP testing
    return random.choice(ALLOWED_DIAGNOSES)


def main():
    patients = pd.read_csv(PATIENTS_CSV)
    conditions = pd.read_csv(CONDITIONS_CSV)

    # Pick one condition description per patient (latest)
    latest_cond = (
        conditions.sort_values("START")
        .groupby("PATIENT")["DESCRIPTION"]
        .last()
        .reset_index()
    )

    merged = patients.merge(latest_cond, left_on="Id", right_on="PATIENT", how="left")
    merged = merged.head(200)

    rows = []
    today = datetime.today()
    for idx, r in merged.iterrows():
        bday = str(r["BIRTHDATE"])
        age = today.year - int(bday[:4])
        gender = "M" if str(r.get("GENDER", "M")).upper().startswith("M") else "F"
        pb_code = random.choice(list(STATE_INFO.keys()))
        state_name, postcodes = STATE_INFO[pb_code]

        nric = make_malaysian_nric(bday, gender, pb_code)
        phone = make_my_phone()

        # Strip random digits Synthea appends to names
        first = re.sub(r"\d+", "", str(r.get("FIRST", "Patient"))).strip()
        last = re.sub(r"\d+", "", str(r.get("LAST", ""))).strip()
        full_name = f"{first} {last}".strip()

        diag_desc = str(r.get("DESCRIPTION", "General checkup"))
        diag_code = map_diagnosis(diag_desc)

        rows.append(
            {
                "patient_id": f"P{idx + 1:04d}",
                "name": full_name,
                "nric": nric,
                "phone": phone,
                "age": age,
                "gender": gender,
                "postcode": random.choice(postcodes),
                "state": state_name,
                "diagnosis_code": diag_code,
                "clinical_note": (
                    f"Patient {full_name} (NRIC {nric}, tel {phone}) presented with {diag_desc}."
                ),
            }
        )

    out_df = pd.DataFrame(rows)
    out_df.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")
    print(f"[OK] Saved {len(out_df)} Malaysian synthetic rows to {OUTPUT_CSV}")
    print("\nDiagnosis distribution:")
    print(out_df["diagnosis_code"].value_counts())


if __name__ == "__main__":
    main()
