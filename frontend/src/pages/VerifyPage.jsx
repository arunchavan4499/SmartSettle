import { useState } from "react";
import { ShieldCheck, CheckCircle, AlertTriangle, Loader } from "lucide-react";
import FileUpload from "../components/FileUpload";
import { verifySubmission } from "../api";

export default function VerifyPage() {
  const [txFile, setTxFile] = useState(null);
  const [subFile, setSubFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  async function handleVerify() {
    setLoading(true);
    setResult(null);

    try {
      const data = await verifySubmission(txFile, subFile);
      setResult(data);
      setError(null);
    } catch (err) {
      setError(err.message || "Failed to connect to backend. Is the FastAPI server running?");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <div className="page-header">
        <h1>Verify Submission</h1>
        <p>Check a submission against the transaction set for violations</p>
      </div>

      <div className="card section">
        <div className="card-header">
          <div className="icon">
            <ShieldCheck size={18} />
          </div>
          <h2>Upload Files</h2>
        </div>

        <div className="form-row">
          <FileUpload
            label="Transactions CSV"
            accept=".csv"
            file={txFile}
            onFileSelect={setTxFile}
            hint="transactions.csv"
          />
          <FileUpload
            label="Submission JSON"
            accept=".json"
            file={subFile}
            onFileSelect={setSubFile}
            hint="submission.json"
          />
        </div>
      </div>

      <div className="form-actions section">
        <button
          className="btn btn-primary"
          disabled={!txFile || !subFile || loading}
          onClick={handleVerify}
        >
          {loading ? (
            <>
              <Loader size={16} className="spinner" /> Verifying...
            </>
          ) : (
            <>
              <ShieldCheck size={16} /> Verify
            </>
          )}
        </button>
      </div>

      {/* Error */}
      {error && (
        <div className="card section">
          <ul className="error-list">
            <li>{error}</li>
          </ul>
        </div>
      )}

      {/* Results */}
      {result && (
        <div className="card section">
          <div
            className="card-header"
            style={{ marginBottom: 24 }}
          >
            <div
              className="icon"
              style={{
                background: result.valid ? "var(--success-bg)" : "var(--danger-bg)",
                color: result.valid ? "var(--success)" : "var(--danger)",
              }}
            >
              {result.valid ? <CheckCircle size={18} /> : <AlertTriangle size={18} />}
            </div>
            <h2>{result.valid ? "Submission Valid" : "Submission Invalid"}</h2>
          </div>

          {/* Cost */}
          <div className="stats-grid" style={{ marginBottom: 20 }}>
            <div className="stat-card">
              <div className="stat-label">Computed Cost</div>
              <div className="stat-value accent">₹{result.computed_cost?.toFixed(2)}</div>
            </div>
            <div className="stat-card">
              <div className="stat-label">Status</div>
              <div className={`stat-value ${result.valid ? "success" : "danger"}`}>
                {result.valid ? "PASS" : "FAIL"}
              </div>
            </div>
            <div className="stat-card">
              <div className="stat-label">Errors</div>
              <div className={`stat-value ${result.errors?.length > 0 ? "danger" : "success"}`}>
                {result.errors?.length ?? 0}
              </div>
            </div>
          </div>

          {/* Errors list */}
          {result.errors && result.errors.length > 0 && (
            <div>
              <h3 className="section-title">Errors</h3>
              <ul className="error-list">
                {result.errors.map((err, i) => (
                  <li key={i}>{err}</li>
                ))}
              </ul>
            </div>
          )}

          {result.valid && result.errors?.length === 0 && (
            <div
              style={{
                textAlign: "center",
                padding: "20px",
                color: "var(--success)",
                fontSize: "0.9rem",
              }}
            >
              <CheckCircle size={40} style={{ marginBottom: 8 }} />
              <div>No errors — submission is valid and ready for judging.</div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
