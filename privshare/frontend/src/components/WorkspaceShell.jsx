import React, { useState } from "react";

const ROLE_TOKENS = {
  CUSTODIAN: "token-custodian-123",
  AUDITOR: "token-admin-123",
};

const NAV_ITEMS = [
  { id: "dashboard", label: "Dashboard" },
  { id: "wizard", label: "New De-identification" },
  { id: "audit", label: "Audit Logs" },
  { id: "policies", label: "PDPA Policies" },
];

export default function WorkspaceShell({
  children,
  activeTab = "wizard",
  onTabChange,
  token,
  onTokenChange,
  workspaceName = "Hospital Kuala Lumpur",
  userEmail = "dpo@hospitalkl.gov.my",
}) {
  const [authenticated, setAuthenticated] = useState(Boolean(token));
  const [email, setEmail] = useState(userEmail);
  const [password, setPassword] = useState("••••••••••••");
  const [role, setRole] = useState("CUSTODIAN");
  const [showPassword, setShowPassword] = useState(false);

  function handleSignIn(e) {
    e.preventDefault();
    const mappedToken = ROLE_TOKENS[role] || ROLE_TOKENS.CUSTODIAN;
    if (onTokenChange) onTokenChange(mappedToken);
    setAuthenticated(true);
  }

  function handleSignOut() {
    setAuthenticated(false);
  }

  if (!authenticated) {
    return (
      <div
        style={{
          minHeight: "100vh",
          display: "grid",
          gridTemplateColumns: "1fr 1fr",
          fontFamily: "system-ui, -apple-system, sans-serif",
          background: "#ffffff",
        }}
      >
        <div
          style={{
            background: "linear-gradient(160deg, #0f4c81 0%, #0b2e6b 100%)",
            color: "#ffffff",
            padding: "48px 56px",
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
          }}
        >
          <div>
            <div
              style={{
                fontWeight: 700,
                fontSize: 22,
                letterSpacing: "-0.02em",
              }}
            >
              PrivShare
            </div>
            <div
              style={{
                fontSize: 11,
                opacity: 0.8,
                marginTop: 24,
                letterSpacing: "0.08em",
              }}
            >
              BUILT FOR MALAYSIAN HEALTHCARE
            </div>
            <h1
              style={{ fontSize: 42, lineHeight: 1.1, margin: "12px 0 16px" }}
            >
              Share insights.
              <br />
              Protect identities.
            </h1>
            <p
              style={{
                maxWidth: 420,
                opacity: 0.9,
                lineHeight: 1.5,
                fontSize: 15,
              }}
            >
              Healthcare Data De-identification and Privacy Risk Assessment
              System for External Data Sharing.
            </p>
            <div
              style={{
                marginTop: 24,
                padding: "12px 16px",
                borderRadius: 8,
                background: "rgba(255,255,255,0.12)",
                fontSize: 13,
              }}
            >
              <strong>PDPA Circular No. 2/2025 Compliant</strong>
              <div style={{ opacity: 0.85 }}>Health Data Sanitization</div>
            </div>
          </div>
          <div style={{ fontSize: 12, opacity: 0.75 }}>
            Confidential by design. Accountable at every step.
          </div>
        </div>

        <form
          onSubmit={handleSignIn}
          style={{
            padding: "64px 72px",
            display: "flex",
            flexDirection: "column",
            justifyContent: "center",
            maxWidth: 520,
            width: "100%",
          }}
        >
          <div
            style={{
              fontSize: 11,
              color: "#2563eb",
              fontWeight: 700,
              letterSpacing: "0.08em",
            }}
          >
            HOSPITAL WORKSPACE
          </div>
          <h2 style={{ fontSize: 32, margin: "8px 0 6px", color: "#0f172a" }}>
            Welcome back
          </h2>
          <p style={{ color: "#64748b", marginTop: 0, marginBottom: 28 }}>
            Sign in to securely prepare health data for sharing.
          </p>

          <label
            style={{
              fontSize: 13,
              fontWeight: 600,
              color: "#334155",
              marginBottom: 6,
            }}
          >
            Email address
          </label>
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            style={{
              padding: "10px 12px",
              border: "1px solid #cbd5e1",
              borderRadius: 6,
              marginBottom: 16,
            }}
          />

          <label
            style={{
              fontSize: 13,
              fontWeight: 600,
              color: "#334155",
              marginBottom: 6,
            }}
          >
            Password
          </label>
          <div style={{ display: "flex", gap: 8, marginBottom: 18 }}>
            <input
              type={showPassword ? "text" : "password"}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              style={{
                flex: 1,
                padding: "10px 12px",
                border: "1px solid #cbd5e1",
                borderRadius: 6,
              }}
            />
            <button
              type="button"
              onClick={() => setShowPassword((v) => !v)}
              style={{
                padding: "0 12px",
                border: "1px solid #cbd5e1",
                borderRadius: 6,
                background: "#f8fafc",
              }}
            >
              {showPassword ? "Hide" : "Show"}
            </button>
          </div>

          <div
            style={{
              fontSize: 13,
              fontWeight: 600,
              color: "#334155",
              marginBottom: 8,
            }}
          >
            Sign in as
          </div>
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "1fr 1fr",
              gap: 10,
              marginBottom: 24,
            }}
          >
            {[
              { key: "CUSTODIAN", label: "Data Custodian" },
              { key: "AUDITOR", label: "Compliance Auditor" },
            ].map((item) => {
              const active = role === item.key;
              return (
                <button
                  key={item.key}
                  type="button"
                  onClick={() => setRole(item.key)}
                  style={{
                    padding: "12px",
                    borderRadius: 8,
                    border: active ? "2px solid #2563eb" : "1px solid #cbd5e1",
                    background: active ? "#eff6ff" : "#f8fafc",
                    color: active ? "#1d4ed8" : "#475569",
                    fontWeight: 600,
                    cursor: "pointer",
                  }}
                >
                  {item.label}
                </button>
              );
            })}
          </div>

          <button
            type="submit"
            style={{
              padding: "12px 16px",
              borderRadius: 8,
              border: "none",
              background: "#1d4ed8",
              color: "#ffffff",
              fontWeight: 600,
              fontSize: 15,
              cursor: "pointer",
            }}
          >
            Sign In -&gt;
          </button>

          <p style={{ fontSize: 12, color: "#64748b", marginTop: 16 }}>
            Authorized hospital personnel only. Your activity is audited.
          </p>
        </form>
      </div>
    );
  }

  return (
    <div
      style={{
        minHeight: "100vh",
        display: "grid",
        gridTemplateColumns: "240px 1fr",
        fontFamily: "system-ui, -apple-system, sans-serif",
        background: "#f8fafc",
      }}
    >
      <aside
        style={{
          background: "#ffffff",
          borderRight: "1px solid #e2e8f0",
          padding: "20px 14px",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
        }}
      >
        <div>
          <div
            style={{
              padding: "4px 10px 20px",
              borderBottom: "1px solid #f1f5f9",
            }}
          >
            <div style={{ fontWeight: 700, fontSize: 20, color: "#0f172a" }}>
              PrivShare
            </div>
            <div
              style={{
                fontSize: 10,
                letterSpacing: "0.08em",
                color: "#64748b",
                marginTop: 2,
              }}
            >
              HEALTH DATA PRIVACY
            </div>
          </div>

          <nav
            style={{
              display: "flex",
              flexDirection: "column",
              gap: 4,
              marginTop: 14,
            }}
          >
            {NAV_ITEMS.map((item) => {
              const isActive = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => onTabChange && onTabChange(item.id)}
                  style={{
                    textAlign: "left",
                    padding: "10px 12px",
                    borderRadius: 8,
                    border: "none",
                    background: isActive ? "#eff6ff" : "transparent",
                    color: isActive ? "#1d4ed8" : "#334155",
                    fontWeight: isActive ? 600 : 500,
                    cursor: "pointer",
                  }}
                >
                  {item.label}
                </button>
              );
            })}
          </nav>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <div
            style={{
              padding: 12,
              borderRadius: 10,
              border: "1px solid #e2e8f0",
              background: "#f8fafc",
              fontSize: 12,
            }}
          >
            <div style={{ fontWeight: 700, color: "#0f172a" }}>
              {workspaceName}
            </div>
            <div style={{ color: "#64748b", marginTop: 2 }}>
              Secure hospital workspace
            </div>
          </div>

          <button
            type="button"
            onClick={handleSignOut}
            style={{
              textAlign: "left",
              padding: "8px 12px",
              borderRadius: 8,
              border: "1px solid #e2e8f0",
              background: "#ffffff",
              color: "#475569",
              fontSize: 13,
              cursor: "pointer",
            }}
          >
            Sign out
          </button>
          <div style={{ fontSize: 11, color: "#94a3b8", paddingLeft: 4 }}>
            PrivShare v1.0 · Prototype
          </div>
        </div>
      </aside>

      <div style={{ display: "flex", flexDirection: "column", minWidth: 0 }}>
        <header
          style={{
            background: "#ffffff",
            borderBottom: "1px solid #e2e8f0",
            padding: "12px 24px",
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            fontSize: 13,
          }}
        >
          <div>
            <span style={{ color: "#64748b" }}>Workspace / </span>
            <strong style={{ color: "#0f172a" }}>
              {NAV_ITEMS.find((n) => n.id === activeTab)?.label ||
                "External data sharing"}
            </strong>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <span
              style={{
                padding: "4px 10px",
                borderRadius: 999,
                background: "#eff6ff",
                color: "#1d4ed8",
                fontSize: 11,
                fontWeight: 700,
              }}
            >
              PROTOTYPE DATA
            </span>
            <div style={{ textAlign: "right" }}>
              <div style={{ fontWeight: 600, color: "#0f172a" }}>{email}</div>
              <div style={{ fontSize: 11, color: "#64748b" }}>
                Data Protection Officer
              </div>
            </div>
          </div>
        </header>

        <main style={{ padding: 24, flex: 1 }}>{children}</main>
      </div>
    </div>
  );
}
