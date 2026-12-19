import React from "react";

export default function GovernanceExportPanel({
  exportId = "EXP-2026-0142",
  filename = "dataset_anonymized.csv",
  recipient = "University Research Partner",
  kThreshold = 5,
  lThreshold = 2,
  maskingLabel = "MyKad Masked",
  sha256Hash = "",
  trafficLight = "GREEN",
  dpEngine = null,
  onDownloadZip,
  onDownloadCsvOnly,
  onDownloadReportPdf,
  disabled = false,
}) {
  const isLocked = trafficLight === "RED";

  function handleCsvDownload() {
    if (onDownloadCsvOnly) {
      onDownloadCsvOnly();
      return;
    }
    if (onDownloadZip) onDownloadZip();
  }

  function handlePdfDownload() {
    if (onDownloadReportPdf) {
      onDownloadReportPdf();
      return;
    }
    if (onDownloadZip) onDownloadZip();
  }

  return (
    <section
      style={{
        background: "#ffffff",
        border: "1px solid #e2e8f0",
        borderRadius: 12,
        padding: 24,
        marginTop: 20,
        fontFamily: "system-ui, -apple-system, sans-serif",
      }}
    >
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          gap: 12,
          marginBottom: 14,
        }}
      >
        <div>
          <h3 style={{ margin: 0, fontSize: 18, color: "#0f172a" }}>
            Export Certificate
          </h3>
          <div
            style={{
              fontSize: 15,
              fontWeight: 700,
              color: "#1e293b",
              marginTop: 4,
            }}
          >
            {filename}
          </div>
        </div>
        <span
          style={{
            padding: "5px 12px",
            borderRadius: 999,
            fontSize: 11,
            fontWeight: 700,
            background: isLocked ? "#fee2e2" : "#dcfce7",
            color: isLocked ? "#991b1b" : "#166534",
          }}
        >
          {isLocked ? "EXPORT LOCKED" : "LINKAGE TEST PASSED"}
        </span>
      </div>

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "1fr 1fr",
          gap: 16,
          padding: "12px 0",
          borderTop: "1px solid #f1f5f9",
          borderBottom: "1px solid #f1f5f9",
          marginBottom: 16,
        }}
      >
        <div>
          <div
            style={{
              fontSize: 11,
              fontWeight: 700,
              color: "#64748b",
              letterSpacing: "0.06em",
            }}
          >
            RECIPIENT
          </div>
          <div
            style={{
              fontSize: 14,
              fontWeight: 600,
              color: "#0f172a",
              marginTop: 4,
            }}
          >
            {recipient}
          </div>
        </div>

        <div>
          <div
            style={{
              fontSize: 11,
              fontWeight: 700,
              color: "#64748b",
              letterSpacing: "0.06em",
            }}
          >
            DE-IDENTIFICATION POLICY
          </div>
          <div
            style={{ display: "flex", flexWrap: "wrap", gap: 6, marginTop: 6 }}
          >
            <span
              style={{
                padding: "3px 10px",
                borderRadius: 999,
                background: "#dcfce7",
                color: "#166534",
                fontSize: 12,
                fontWeight: 600,
              }}
            >
              k = {kThreshold}
            </span>
            <span
              style={{
                padding: "3px 10px",
                borderRadius: 999,
                background: "#dcfce7",
                color: "#166534",
                fontSize: 12,
                fontWeight: 600,
              }}
            >
              l = {lThreshold}
            </span>
            <span
              style={{
                padding: "3px 10px",
                borderRadius: 999,
                background: "#eff6ff",
                color: "#1d4ed8",
                fontSize: 12,
                fontWeight: 600,
              }}
            >
              {maskingLabel}
            </span>
            {dpEngine && (
              <span
                style={{
                  padding: "3px 10px",
                  borderRadius: 999,
                  background: "#f1f5f9",
                  color: "#334155",
                  fontSize: 12,
                  fontWeight: 600,
                }}
              >
                DP: {dpEngine}
              </span>
            )}
          </div>
        </div>
      </div>

      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          gap: 12,
          padding: "10px 14px",
          borderRadius: 8,
          background: "#f8fafc",
          border: "1px solid #e2e8f0",
          marginBottom: 18,
          fontSize: 13,
        }}
      >
        <div>
          <strong style={{ color: "#475569", marginRight: 10 }}>SHA-256</strong>
          <code style={{ color: "#0f172a", wordBreak: "break-all" }}>
            {sha256Hash || "Pending export (computed on package generation)"}
          </code>
        </div>
        <span style={{ fontSize: 12, color: "#64748b", whiteSpace: "nowrap" }}>
          Release integrity fingerprint
        </span>
      </div>

      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "space-between",
          alignItems: "center",
          gap: 12,
        }}
      >
        <div style={{ display: "flex", flexWrap: "wrap", gap: 10 }}>
          <button
            type="button"
            onClick={onDownloadZip}
            disabled={disabled || isLocked}
            style={{
              padding: "10px 16px",
              borderRadius: 8,
              border: "none",
              background: isLocked ? "#94a3b8" : "#1d4ed8",
              color: "#ffffff",
              fontWeight: 600,
              cursor: disabled || isLocked ? "not-allowed" : "pointer",
            }}
          >
            {isLocked ? "Export Locked (RED)" : "Export Package (.zip)"}
          </button>

          <button
            type="button"
            onClick={handleCsvDownload}
            disabled={disabled || isLocked}
            style={{
              padding: "10px 16px",
              borderRadius: 8,
              border: "1px solid #cbd5e1",
              background: "#ffffff",
              color: "#0f172a",
              fontWeight: 600,
              cursor: disabled || isLocked ? "not-allowed" : "pointer",
            }}
          >
            Download Anonymized CSV
          </button>

          <button
            type="button"
            onClick={handlePdfDownload}
            disabled={disabled || isLocked}
            style={{
              padding: "10px 16px",
              borderRadius: 8,
              border: "1px solid #2563eb",
              background: "#eff6ff",
              color: "#1d4ed8",
              fontWeight: 600,
              cursor: disabled || isLocked ? "not-allowed" : "pointer",
            }}
          >
            Download PDPA Compliance Report PDF
          </button>
        </div>

        <div style={{ fontSize: 12, color: "#64748b" }}>
          Export ID {exportId}
        </div>
      </div>
    </section>
  );
}
