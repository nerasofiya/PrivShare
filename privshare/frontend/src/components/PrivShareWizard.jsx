import React, { useMemo, useState } from "react";

const API_BASE = "http://127.0.0.1:8000";

function roleBadge(role) {
  if (role === "direct_identifier") {
    return {
      label: "Red — Direct ID (auto-removed)",
      tone: "#fee2e2",
      color: "#991b1b",
    };
  }
  if (role === "quasi_identifier") {
    return {
      label: "Yellow — Clue (group/generalize)",
      tone: "#fef3c7",
      color: "#92400e",
    };
  }
  return {
    label: "Green — Medical data to keep",
    tone: "#dcfce7",
    color: "#166534",
  };
}

function computeTrafficLight(klResult, linkageAfter) {
  if (!klResult)
    return { status: "YELLOW", label: "Pending Check", riskPct: 50 };
  const linkageRate = Number(linkageAfter?.linkage_rate_pct ?? 100);
  const kOk = Boolean(klResult.passes_k_anonymity);
  const lOk = Boolean(klResult.passes_l_diversity);

  if (kOk && lOk && linkageRate < 5) {
    return { status: "GREEN", label: "Safe to Share", riskPct: linkageRate };
  }
  if (linkageRate < 35) {
    return { status: "YELLOW", label: "Needs Review", riskPct: linkageRate };
  }
  return {
    status: "RED",
    label: "Unsafe — Export Locked",
    riskPct: linkageRate,
  };
}

export default function PrivShareWizard() {
  const [token, setToken] = useState("token-custodian-123");
  const [step, setStep] = useState(1);

  // Step 1: Purpose & strictness
  const [purpose, setPurpose] = useState("university_research");
  const [strictness, setStrictness] = useState(0.6);
  const [preset, setPreset] = useState(null);

  // Step 2: Upload & profile
  const [datasetLabel, setDatasetLabel] = useState("psych_demo");
  const [file, setFile] = useState(null);
  const [profileCols, setProfileCols] = useState([]);

  // Step 3: Masking & preview
  const [maskResult, setMaskResult] = useState(null);
  const [previewData, setPreviewData] = useState(null);

  // Step 4 & 5: Risk metrics & export
  const [klResult, setKlResult] = useState(null);
  const [receiptSha, setReceiptSha] = useState("");
  const [exportMeta, setExportMeta] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const headers = useMemo(
    () => ({ Authorization: `Bearer ${token.trim()}` }),
    [token],
  );

  const trafficLight = useMemo(
    () => computeTrafficLight(klResult, previewData?.after_linkage),
    [klResult, previewData],
  );

  async function apiJson(path, options = {}) {
    const res = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers: { ...headers, ...(options.headers || {}) },
    });
    if (!res.ok) {
      const txt = await res.text();
      throw new Error(`${res.status}: ${txt}`);
    }
    return res.json();
  }

  async function handlePresetAndNext() {
    setBusy(true);
    setError("");
    try {
      const data = await apiJson("/wizard/presets", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ purpose, strictness }),
      });
      setPreset(data);
      setStep(2);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleUploadAndProfile() {
    if (!file) {
      setError("Please choose a .csv or .json file first.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const form = new FormData();
      form.append("file", file);
      await apiJson(
        `/dataset/upload-memory?dataset_label=${encodeURIComponent(datasetLabel)}`,
        { method: "POST", body: form },
      );
      const prof = await apiJson(
        `/dataset/${encodeURIComponent(datasetLabel)}/profile`,
        { method: "POST" },
      );
      setProfileCols(prof.columns || []);
      setStep(3);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleMaskPreviewAndCheck() {
    setBusy(true);
    setError("");
    try {
      const overrides = {};
      for (const col of profileCols) {
        if (col.suggested_role === "direct_identifier") {
          overrides[col.column] = "drop";
        }
      }
      const masked = await apiJson(
        `/dataset/${encodeURIComponent(datasetLabel)}/mask`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ action_overrides: overrides }),
        },
      );
      setMaskResult(masked);

      const ageBandSize = preset?.age_band_size ?? 10;
      const postcodePrefixLen = preset?.postcode_prefix_len ?? 2;
      const maskedLabel =
        masked.masked_dataset_label || `${datasetLabel}_masked`;

      const preview = await apiJson("/wizard/preview-and-linkage", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          raw_dataset_label: datasetLabel,
          masked_dataset_label: maskedLabel,
          quasi_identifiers: ["age", "postcode"],
          limit: 10,
          age_band_size: ageBandSize,
          postcode_prefix_len: postcodePrefixLen,
        }),
      });
      setPreviewData(preview);

      const kl = await apiJson(
        `/dataset/${encodeURIComponent(maskedLabel)}/kl-metrics`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            quasi_identifiers: ["age", "postcode"],
            sensitive_column: "diagnosis_code",
            k_threshold: preset?.k_threshold ?? 5,
            l_threshold: preset?.l_threshold ?? 2,
            age_band_size: ageBandSize,
            postcode_prefix_len: postcodePrefixLen,
          }),
        },
      );
      setKlResult(kl);
      setStep(4);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleExportPackage() {
    if (trafficLight.status === "RED") return;

    // wizard.py requires a non-empty override_reason when traffic_light is YELLOW
    let overrideReason = null;
    if (trafficLight.status === "YELLOW") {
      const entered = window.prompt(
        `Dataset is YELLOW (${trafficLight.riskPct}% linkage risk). Enter an override reason to export:`,
      );
      if (!entered || !entered.trim()) {
        setError(
          "Export cancelled: an override reason is required for YELLOW status.",
        );
        return;
      }
      overrideReason = entered.trim();
    }

    setBusy(true);
    setError("");
    try {
      const maskedLabel =
        maskResult?.masked_dataset_label || `${datasetLabel}_masked`;
      const res = await fetch(`${API_BASE}/wizard/export-package`, {
        method: "POST",
        headers: { ...headers, "Content-Type": "application/json" },
        body: JSON.stringify({
          dataset_label: maskedLabel,
          purpose,
          recipient_name: preset?.label || "External Recipient",
          quasi_identifiers: ["age", "postcode"],
          sensitive_column: "diagnosis_code",
          k_value: preset?.k_threshold ?? 5,
          l_value: preset?.l_threshold ?? 2,
          age_band_size: preset?.age_band_size ?? 10,
          postcode_prefix_len: preset?.postcode_prefix_len ?? 2,
          epsilon: preset?.epsilon ?? 1.0,
          override_reason: overrideReason,
        }),
      });
      if (!res.ok) {
        throw new Error(`${res.status}: ${await res.text()}`);
      }
      const sha = res.headers.get("X-PrivShare-Receipt-SHA256") || "";
      setReceiptSha(sha);
      setExportMeta({
        filename: `${maskedLabel}_package.zip`,
        epsilon: preset?.epsilon ?? 1.0,
        purpose,
      });

      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${maskedLabel}_package.zip`;
      a.click();
      URL.revokeObjectURL(url);
      setStep(5);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  const beforeRows = previewData?.preview?.before || [];
  const afterRows = previewData?.preview?.after || [];
  const maskedLabel =
    maskResult?.masked_dataset_label || `${datasetLabel}_masked`;

  return (
    <div
      style={{
        maxWidth: 960,
        margin: "24px auto",
        fontFamily: "system-ui, sans-serif",
      }}
    >
      <h2>PrivShare Guided Release Wizard</h2>

      <div style={{ display: "flex", gap: 8, marginBottom: 16 }}>
        <input
          value={token}
          onChange={(e) => setToken(e.target.value)}
          placeholder="Bearer token"
          style={{ flex: 1, padding: 8 }}
        />
        <input
          value={datasetLabel}
          onChange={(e) => setDatasetLabel(e.target.value)}
          placeholder="Dataset label"
          style={{ width: 200, padding: 8 }}
        />
      </div>

      {error && (
        <div
          style={{
            padding: 12,
            background: "#fee2e2",
            color: "#991b1b",
            marginBottom: 16,
          }}
        >
          {error}
        </div>
      )}

      {step === 1 && (
        <section>
          <h3>1. Select Recipient & Privacy Balance</h3>
          <select
            value={purpose}
            onChange={(e) => setPurpose(e.target.value)}
            style={{ padding: 8 }}
          >
            <option value="university_research">
              University Research Partner
            </option>
            <option value="public_report">Public / External Report</option>
            <option value="internal_audit">Internal Quality / Audit</option>
          </select>
          <div style={{ marginTop: 12 }}>
            <label>
              Strict Privacy ({Math.round(strictness * 100)}%) ↔ More Detail
              <input
                type="range"
                min="0"
                max="1"
                step="0.05"
                value={strictness}
                onChange={(e) => setStrictness(Number(e.target.value))}
                style={{ display: "block", width: 320 }}
              />
            </label>
          </div>
          <button
            onClick={handlePresetAndNext}
            disabled={busy}
            style={{ marginTop: 12, padding: "8px 16px" }}
          >
            {busy ? "Applying..." : "Confirm Purpose & Continue"}
          </button>
        </section>
      )}

      {step === 2 && (
        <section>
          <h3>2. Upload File & Confirm Column Labels</h3>
          {preset && <p>{preset.summary_text}</p>}
          <input
            type="file"
            accept=".csv,.json"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
          />
          <button
            onClick={handleUploadAndProfile}
            disabled={busy}
            style={{ marginLeft: 12, padding: "8px 16px" }}
          >
            {busy ? "Scanning..." : "Upload & Scan Columns"}
          </button>
        </section>
      )}

      {step === 3 && !previewData && (
        <section>
          <h3>3. Confirm Column Labels & Run Safety Check</h3>
          {preset && <p>{preset.summary_text}</p>}

          {profileCols.length > 0 ? (
            <ul style={{ marginTop: 12, paddingLeft: 0, listStyle: "none" }}>
              {profileCols.map((c) => {
                const b = roleBadge(c.suggested_role);
                return (
                  <li
                    key={c.column}
                    style={{
                      background: b.tone,
                      color: b.color,
                      padding: "8px 12px",
                      marginBottom: 6,
                      borderRadius: 6,
                    }}
                  >
                    <strong>{c.column}</strong> — {b.label}
                  </li>
                );
              })}
            </ul>
          ) : (
            <p>
              No column labels returned yet. You can still run the safety check.
            </p>
          )}

          <div style={{ display: "flex", gap: 8, marginTop: 12 }}>
            <button
              onClick={() => setStep(2)}
              disabled={busy}
              style={{ padding: "8px 16px" }}
            >
              Back to Upload
            </button>
            <button
              onClick={handleMaskPreviewAndCheck}
              disabled={busy}
              style={{ padding: "8px 16px" }}
            >
              {busy ? "Masking & Checking..." : "Confirm & Run Safety Check"}
            </button>
          </div>
        </section>
      )}

      {(step === 3 || step === 4 || step === 5) && previewData && (
        <section>
          <h3>3 & 4. Linkage Check & Traffic-Light Gate</h3>
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "1fr 1fr",
              gap: 12,
              marginBottom: 16,
            }}
          >
            <div
              style={{ border: "1px solid #ddd", padding: 12, borderRadius: 8 }}
            >
              <strong>Before PrivShare</strong>
              <p>{previewData.before_linkage?.plain_text}</p>
            </div>
            <div
              style={{ border: "1px solid #ddd", padding: 12, borderRadius: 8 }}
            >
              <strong>After PrivShare</strong>
              <p>{previewData.after_linkage?.plain_text}</p>
            </div>
          </div>

          <div
            style={{
              padding: 12,
              border: "1px solid #ccc",
              borderRadius: 8,
              marginBottom: 16,
            }}
          >
            <strong>Status: {trafficLight.status}</strong> —{" "}
            {trafficLight.label} ({trafficLight.riskPct}% linkage risk)
            {preset && (
              <div style={{ fontSize: 13, marginTop: 4, color: "#475569" }}>
                Active policy: k≥{preset.k_threshold}, l≥{preset.l_threshold},
                ε={preset.epsilon}, age band={preset.age_band_size}, postcode
                prefix={preset.postcode_prefix_len}
              </div>
            )}
          </div>

          <h4>Before vs. After Preview (First {beforeRows.length} Rows)</h4>
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "1fr 1fr",
              gap: 12,
              overflowX: "auto",
            }}
          >
            <pre style={{ background: "#f8fafc", padding: 10, fontSize: 12 }}>
              {JSON.stringify(beforeRows, null, 2)}
            </pre>
            <pre style={{ background: "#f0fdf4", padding: 10, fontSize: 12 }}>
              {JSON.stringify(afterRows, null, 2)}
            </pre>
          </div>

          <div style={{ marginTop: 16 }}>
            <button
              onClick={handleExportPackage}
              disabled={busy || trafficLight.status === "RED"}
              style={{ padding: "10px 18px" }}
            >
              {trafficLight.status === "RED"
                ? "Export Locked (High Risk)"
                : busy
                  ? "Packaging..."
                  : "Export Anonymized Package (.zip)"}
            </button>
          </div>

          {step === 5 && (
            <div
              style={{
                marginTop: 12,
                padding: 10,
                background: "#dcfce7",
                color: "#166534",
                borderRadius: 6,
              }}
            >
              Package exported for <strong>{maskedLabel}</strong>
              {exportMeta
                ? ` (ε=${exportMeta.epsilon}, ${exportMeta.purpose})`
                : ""}
              .
            </div>
          )}

          {receiptSha && (
            <p style={{ marginTop: 12 }}>
              <strong>SHA-256 Receipt:</strong> <code>{receiptSha}</code>
            </p>
          )}
        </section>
      )}
    </div>
  );
}
