import React, { useState } from "react";
import WorkspaceShell from "./WorkspaceShell";
import PrivShareWizard from "./PrivShareWizard";
import GovernanceExportPanel from "./GovernanceExportPanel";
import AuditHistory from "./AuditHistory";

export default function DemoWorkspace() {
  const [activeTab, setActiveTab] = useState("wizard");
  const [token, setToken] = useState("token-custodian-123");

  return (
    <WorkspaceShell
      activeTab={activeTab}
      onTabChange={setActiveTab}
      token={token}
      onTokenChange={setToken}
    >
      {activeTab === "wizard" && (
        <>
          <PrivShareWizard />
          <GovernanceExportPanel />
        </>
      )}

      {activeTab === "audit" && <AuditHistory token={token} />}

      {activeTab === "dashboard" && (
        <section
          style={{
            background: "#ffffff",
            border: "1px solid #e2e8f0",
            borderRadius: 12,
            padding: 24,
          }}
        >
          <h3 style={{ marginTop: 0 }}>PrivShare Readiness Snapshot</h3>
          <p style={{ color: "#475569", marginBottom: 16 }}>
            RAM-only ingestion, Malaysian MyKad profiling, k/l risk checks, and
            SHA-256 export logging.
          </p>
          <button
            type="button"
            onClick={() => setActiveTab("wizard")}
            style={{
              padding: "10px 16px",
              borderRadius: 8,
              border: "none",
              background: "#1d4ed8",
              color: "#fff",
              fontWeight: 600,
            }}
          >
            Open New De-identification
          </button>
        </section>
      )}

      {activeTab === "policies" && (
        <section
          style={{
            background: "#ffffff",
            border: "1px solid #e2e8f0",
            borderRadius: 12,
            padding: 24,
          }}
        >
          <h3 style={{ marginTop: 0 }}>PDPA Circular No. 2/2025 Baseline</h3>
          <ul style={{ color: "#334155", lineHeight: 1.7 }}>
            <li>
              Direct identifiers (MyKad/NRIC, names, phones) stripped or hashed
              prior to export.
            </li>
            <li>
              Quasi-identifiers generalized via age bands and postcode prefixes.
            </li>
            <li>
              Exports blocked on RED risk and recorded with SHA-256 digests in
              audit_logs.
            </li>
          </ul>
        </section>
      )}
    </WorkspaceShell>
  );
}
