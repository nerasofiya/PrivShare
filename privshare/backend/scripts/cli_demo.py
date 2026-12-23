# Demo using terminal
import tkinter as tk
from tkinter import filedialog
import requests

BASE_URL = "http://127.0.0.1:8000"


def pick_csv_file() -> str:
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    file_path = filedialog.askopenfilename(
        title="Select a Healthcare CSV/JSON File",
        filetypes=[("CSV and JSON files", "*.csv *.json"), ("All files", "*.*")],
    )
    root.destroy()
    return file_path


def main():
    print("=== PrivShare Backend CLI Demo ===")

    # 1. Login
    username = input("Login username [custodian1]: ").strip() or "custodian1"
    login_res = requests.post(f"{BASE_URL}/auth/login", json={"username": username})
    if login_res.status_code != 200:
        print(f"Login failed: {login_res.text}")
        return
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    print(f"[OK] Logged in as {username}")

    # 2. Pop up file manager to pick file
    print("\nPlease select your dataset file in the popup window...")
    file_path = pick_csv_file()
    if not file_path:
        print("No file selected. Exiting.")
        return
    print(f"[OK] Selected: {file_path}")

    dataset_label = input("Dataset label [psych_demo]: ").strip() or "psych_demo"
    with open(file_path, "rb") as f:
        upload_res = requests.post(
            f"{BASE_URL}/dataset/upload-memory",
            params={"dataset_label": dataset_label},
            headers=headers,
            files={"file": f},
        )
    if upload_res.status_code != 200:
        print(f"Upload failed: {upload_res.text}")
        return
    info = upload_res.json()
    print(f"[OK] Uploaded {info['rows']} rows, columns: {info['columns']}")

    # 3. Ask how secure you want the data
    print("\nHow would you like to protect this data?")
    print("  1) Moderate   (Internal Audit - less strict, higher utility)")
    print("  2) Balanced   (University Research - standard protection)")
    print("  3) Very Strict (Public Report - strongest privacy, higher noise)")
    choice = input("Choose [1/2/3, default 2]: ").strip() or "2"

    preset_map = {
        "1": ("internal_audit", 0.3),
        "2": ("university_research", 0.5),
        "3": ("public_report", 0.9),
    }
    purpose, strictness = preset_map.get(choice, ("university_research", 0.5))

    preset_res = requests.post(
        f"{BASE_URL}/wizard/presets",
        headers=headers,
        json={"purpose": purpose, "strictness": strictness},
    )
    preset = preset_res.json()
    print(f"\n[Preset] {preset['summary_text']}")

    # 4. Mask direct identifiers
    mask_res = requests.post(
        f"{BASE_URL}/dataset/{dataset_label}/mask",
        headers=headers,
        json={},
    )
    masked_label = mask_res.json()["masked_dataset_label"]
    print(f"[OK] Masked dataset created: {masked_label}")

    # 5. Check k-anonymity & l-diversity
    kl_res = requests.post(
        f"{BASE_URL}/dataset/{masked_label}/kl-metrics",
        headers=headers,
        json={
            "quasi_identifiers": ["age", "postcode"],
            "sensitive_column": "diagnosis_code",
            "k_threshold": preset["k_threshold"],
            "l_threshold": preset["l_threshold"],
            "age_band_size": preset["age_band_size"],
            "postcode_prefix_len": preset["postcode_prefix_len"],
        },
    )
    kl = kl_res.json()
    k_pass = kl["passes_k_anonymity"]
    l_pass = kl["passes_l_diversity"]
    print(
        f"[Metrics] min_k={kl['min_k']} (pass={k_pass}) | min_l={kl['min_l']} (pass={l_pass})"
    )

    # 6. Export package & write to MySQL 5-table audit chain
    if k_pass and l_pass:
        traffic_light, risk_pct = "GREEN", 10.0
    elif k_pass or l_pass:
        traffic_light, risk_pct = "YELLOW", 35.0
    else:
        traffic_light, risk_pct = "RED", 80.0

    print(f"[Status] Traffic Light: {traffic_light} (estimated risk: {risk_pct}%)")

    if traffic_light == "RED":
        print("[BLOCKED] Export locked because dataset is flagged RED.")
        return

    recipient = (
        input("Recipient name [External Partner]: ").strip() or "External Partner"
    )
    export_res = requests.post(
        f"{BASE_URL}/wizard/export-package",
        headers=headers,
        json={
            "dataset_label": masked_label,
            "purpose": purpose,
            "recipient_name": recipient,
            "k_value": preset["k_threshold"],
            "l_value": preset["l_threshold"],
            "k_passed": k_pass,
            "l_passed": l_pass,
            "risk_score_pct": risk_pct,
            "linkage_match_rate": 0.0,
            "traffic_light": traffic_light,
            "epsilon": preset["epsilon"],
        },
    )
    if export_res.status_code != 200:
        print(f"Export failed: {export_res.text}")
        return

    out_zip = f"{masked_label}_package.zip"
    with open(out_zip, "wb") as f:
        f.write(export_res.content)
    print(f"\n[DONE] Saved {out_zip}")
    print(f"[Audit SHA-256] {export_res.headers.get('X-PrivShare-Receipt-SHA256')}")


if __name__ == "__main__":
    main()
