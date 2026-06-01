"use client";

import { AlertTriangle, RefreshCw } from "lucide-react";

interface GlobalErrorProps {
  error: Error & { digest?: string };
  reset: () => void;
}

export default function GlobalError({ error, reset }: GlobalErrorProps) {
  return (
    <html>
      <body style={{ margin: 0, background: "#09090b", color: "#fafafa", fontFamily: "sans-serif" }}>
        <div
          style={{
            minHeight: "100vh",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            padding: "1rem",
          }}
        >
          <div style={{ textAlign: "center", maxWidth: "400px" }}>
            <div
              style={{
                display: "inline-flex",
                alignItems: "center",
                justifyContent: "center",
                width: "72px",
                height: "72px",
                borderRadius: "50%",
                background: "rgba(239,68,68,0.15)",
                marginBottom: "1.5rem",
              }}
            >
              <AlertTriangle style={{ width: "36px", height: "36px", color: "#f87171" }} />
            </div>
            <h1 style={{ fontSize: "1.5rem", fontWeight: 700, marginBottom: "0.5rem" }}>
              Something went wrong
            </h1>
            <p style={{ color: "#71717a", fontSize: "0.875rem", marginBottom: "1.5rem" }}>
              An unexpected error crashed the application.
            </p>
            {process.env.NODE_ENV === "development" && error?.message && (
              <pre
                style={{
                  background: "#18181b",
                  border: "1px solid #27272a",
                  borderRadius: "8px",
                  padding: "12px",
                  fontSize: "0.75rem",
                  color: "#f87171",
                  textAlign: "left",
                  overflowX: "auto",
                  marginBottom: "1.5rem",
                  whiteSpace: "pre-wrap",
                  wordBreak: "break-all",
                }}
              >
                {error.message}
              </pre>
            )}
            <button
              onClick={reset}
              style={{
                display: "inline-flex",
                alignItems: "center",
                gap: "8px",
                background: "#7c3aed",
                color: "#fff",
                border: "none",
                borderRadius: "8px",
                padding: "10px 20px",
                fontSize: "0.875rem",
                fontWeight: 500,
                cursor: "pointer",
              }}
            >
              <RefreshCw style={{ width: "16px", height: "16px" }} />
              Try again
            </button>
          </div>
        </div>
      </body>
    </html>
  );
}
