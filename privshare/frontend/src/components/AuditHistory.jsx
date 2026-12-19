import React, { useState } from "react";

const API_BASE = "http://127.0.0.1:8000";

export default function AuditHistory({ token = "token-custodian-123" }) {
  const [logs, setLogs] = useState([]);
  const [dbError, setDbError] = useState("");
  const [loading, setLoading] = useState(false);

  async function loadLogs() {
    setLoading(true);
    setDbError("");
    try {
      const res = await fetch(`${API_BASE}/audit/recent?limit=10`, {
        headers: { Authorization: `Bearer ${token.trim()}` },
      });
      if (!res.ok) {
        throw new Error(`${res.status}: ${await res.text()}`);
      }
      const data = await res.json();
      setLogs(data.logs || []);
      if (data.db_error) setDbError(data.db_error);
    } catch (e) {
      setDbError(e.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <section
      style={{ marginTop: 24, borderTop: "1px solid #e2e8f0", paddingTop: 16 }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
        <h3 style={{ margin: 0 }}>Recent Export Audit Logs</h3>
        <button
          onClick={loadLogs}
          disabled={loading}
          style={{ padding: "6px 12px" }}
        >
          {loading ? "Loading..." : "Refresh Logs"}
        </button>
      </div>

      {dbError && (
        <p style={{ color: "#991b1b", fontSize: 13, marginTop: 8 }}>
          DB note: {dbError}
        </p>
      )}

      {logs.length > 0 && (
        <table
          style={{
            width: "100%",
            borderCollapse: "collapse",
            marginTop: 10,
            fontSize: 13,
          }}
        >
          <thead>
            <tr>
              <th
                style={{
                  textAlign: "left",
                  borderBottom: "1px solid #cbd5e1",
                  padding: 6,
                }}
              >
                ID
              </th>
              <th
                style={{
                  textAlign: "left",
                  borderBottom: "1px solid #cbd5e1",
                  padding: 6,
                }}
              >
                Dataset
              </th>
              <th
                style={{
                  textAlign: "left",
                  borderBottom: "1px solid #cbd5e1",
                  padding: 6,
                }}
              >
                Recipient
              </th>
              <th
                style={{
                  textAlign: "left",
                  borderBottom: "1px solid #cbd5e1",
                  padding: 6,
                }}
              >
                k
              </th>
              <th
                style={{
                  textAlign: "left",
                  borderBottom: "1px solid #cbd5e1",
                  padding: 6,
                }}
              >
                SHA-256
              </th>
            </tr>
          </thead>
          <tbody>
            {logs.map((row) => (
              <tr key={row.id}>
                <td style={{ padding: 6 }}>{row.id}</td>
                <td style={{ padding: 6 }}>{row.dataset_id}</td>
                <td style={{ padding: 6 }}>{row.recipient}</td>
                <td style={{ padding: 6 }}>{row.k_value}</td>
                <td style={{ padding: 6 }}>
                  <code>{String(row.sha256_hash || "").slice(0, 12)}…</code>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
