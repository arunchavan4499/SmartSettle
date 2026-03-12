import { useState } from "react";
import { PlayCircle, Settings, Loader, Download, Cpu, Clock, HardDrive } from "lucide-react";
import FileUpload from "../components/FileUpload";
import StatsPanel from "../components/StatsPanel";
import AssignmentsTable from "../components/AssignmentsTable";
import { scheduleTransactions } from "../api";

export default function SchedulePage() {
  const [csvFile, setCsvFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  // Options state
  const [enableOutage, setEnableOutage] = useState(false);
  const [outageChannel, setOutageChannel] = useState("Channel_F");
  const [outageStart, setOutageStart] = useState("");
  const [outageEnd, setOutageEnd] = useState("");

  const [enableFeeSpike, setEnableFeeSpike] = useState(false);
  const [feeSpikeChannel, setFeeSpikeChannel] = useState("Channel_F");
  const [feeSpikeMultiplier, setFeeSpikeMultiplier] = useState("");

  async function handleSchedule() {
    setLoading(true);
    setResult(null);

    const options = {};
    if (enableOutage && outageStart && outageEnd) {
      options.outage = {
        channel_id: outageChannel,
        start: parseInt(outageStart, 10),
        end: parseInt(outageEnd, 10),
      };
    }
    if (enableFeeSpike && feeSpikeMultiplier) {
      options.fee_spike = {
        channel_id: feeSpikeChannel,
        multiplier: parseFloat(feeSpikeMultiplier),
      };
    }

    try {
      const data = await scheduleTransactions(csvFile, options);
      setResult(data);
      setError(null);
    } catch (err) {
      setError(err.message || "Failed to connect to backend. Is the FastAPI server running?");
    } finally {
      setLoading(false);
    }
  }

  function downloadSubmission() {
    if (!result) return;
    
    // Create submission.json structure
    const submission = {
      assignments: result.assignments,
      total_system_cost_estimate: result.total_system_cost_estimate
    };
    
    const blob = new Blob([JSON.stringify(submission, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "submission.json";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  }

  return (
    <div>
      <div className="page-header">
        <h1>Schedule Transactions</h1>
        <p>Upload a CSV file and run the optimizer</p>
      </div>

      {/* Algorithm Info */}
      <div className="card section">
        <div className="card-header">
          <div className="icon">
            <Cpu size={18} />
          </div>
          <h2>Algorithm Details</h2>
        </div>
        <div className="stats-grid">
          <div className="stat-card">
            <div className="stat-label">Algorithm</div>
            <div className="stat-value" style={{ fontSize: "1rem" }}>
              Two-Pass Urgency-Scored Greedy
            </div>
            <div style={{ fontSize: "0.75rem", color: "var(--text-muted)", marginTop: 6 }}>
              Breakeven routing + 1-step lookahead
            </div>
          </div>
          <div className="stat-card">
            <div className="stat-label">
              <Clock size={12} style={{ display: "inline", marginRight: 4 }} />
              Time Complexity
            </div>
            <div className="stat-value accent" style={{ fontSize: "1.2rem" }}>
              O(N log N)
            </div>
            <div style={{ fontSize: "0.75rem", color: "var(--text-muted)", marginTop: 6 }}>
              Practical: ~46ms for 1000 txns
            </div>
          </div>
          <div className="stat-card">
            <div className="stat-label">
              <HardDrive size={12} style={{ display: "inline", marginRight: 4 }} />
              Space Complexity
            </div>
            <div className="stat-value accent" style={{ fontSize: "1.2rem" }}>
              O(N)
            </div>
            <div style={{ fontSize: "0.75rem", color: "var(--text-muted)", marginTop: 6 }}>
              Linear in transaction count
            </div>
          </div>
        </div>
      </div>

      {/* Upload */}
      <div className="card section">
        <div className="card-header">
          <div className="icon">
            <PlayCircle size={18} />
          </div>
          <h2>Transaction File</h2>
        </div>
        <FileUpload
          accept=".csv"
          file={csvFile}
          onFileSelect={setCsvFile}
          hint="CSV with columns: tx_id, amount, arrival_time, max_delay, priority"
        />
      </div>

      {/* Options */}
      <div className="card section">
        <div className="card-header">
          <div className="icon">
            <Settings size={18} />
          </div>
          <h2>Scheduling Options</h2>
        </div>

        {/* Outage toggle */}
        <div className="toggle-group">
          <input
            type="checkbox"
            className="toggle"
            checked={enableOutage}
            onChange={(e) => setEnableOutage(e.target.checked)}
            id="outage-toggle"
          />
          <label htmlFor="outage-toggle" className="toggle-label" style={{ margin: 0 }}>
            Channel Outage
          </label>
        </div>
        {enableOutage && (
          <div className="form-row" style={{ marginTop: 12 }}>
            <div className="form-group">
              <label>Channel</label>
              <select
                className="select"
                value={outageChannel}
                onChange={(e) => setOutageChannel(e.target.value)}
              >
                <option value="Channel_F">Channel F (Fast)</option>
                <option value="Channel_S">Channel S (Standard)</option>
                <option value="Channel_B">Channel B (Bulk)</option>
              </select>
            </div>
            <div className="form-group">
              <label>Start Time</label>
              <input
                className="input"
                type="number"
                min="0"
                placeholder="e.g. 10"
                value={outageStart}
                onChange={(e) => setOutageStart(e.target.value)}
              />
            </div>
            <div className="form-group">
              <label>End Time</label>
              <input
                className="input"
                type="number"
                min="0"
                placeholder="e.g. 20"
                value={outageEnd}
                onChange={(e) => setOutageEnd(e.target.value)}
              />
            </div>
          </div>
        )}

        {/* Fee Spike toggle */}
        <div className="toggle-group" style={{ marginTop: 8 }}>
          <input
            type="checkbox"
            className="toggle"
            checked={enableFeeSpike}
            onChange={(e) => setEnableFeeSpike(e.target.checked)}
            id="feespike-toggle"
          />
          <label htmlFor="feespike-toggle" className="toggle-label" style={{ margin: 0 }}>
            Fee Spike
          </label>
        </div>
        {enableFeeSpike && (
          <div className="form-row" style={{ marginTop: 12 }}>
            <div className="form-group">
              <label>Channel</label>
              <select
                className="select"
                value={feeSpikeChannel}
                onChange={(e) => setFeeSpikeChannel(e.target.value)}
              >
                <option value="Channel_F">Channel F (Fast)</option>
                <option value="Channel_S">Channel S (Standard)</option>
                <option value="Channel_B">Channel B (Bulk)</option>
              </select>
            </div>
            <div className="form-group">
              <label>Multiplier</label>
              <input
                className="input"
                type="number"
                min="1"
                step="0.5"
                placeholder="e.g. 2.0"
                value={feeSpikeMultiplier}
                onChange={(e) => setFeeSpikeMultiplier(e.target.value)}
              />
            </div>
          </div>
        )}
      </div>

      {/* Run button */}
      <div className="form-actions section">
        <button
          className="btn btn-primary"
          disabled={!csvFile || loading}
          onClick={handleSchedule}
        >
          {loading ? (
            <>
              <Loader size={16} className="spinner" /> Running...
            </>
          ) : (
            <>
              <PlayCircle size={16} /> Run Scheduler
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
        <>
          <div className="section">
            <h3 className="section-title">Summary</h3>
            <div className="stats-grid">
              <div className="stat-card">
                <div className="stat-label">Total Cost</div>
                <div className="stat-value accent">₹{result.total_system_cost_estimate?.toFixed(2)}</div>
              </div>
              <div className="stat-card">
                <div className="stat-label">Scheduled</div>
                <div className="stat-value success">{result.stats?.scheduled ?? "—"}</div>
              </div>
              <div className="stat-card">
                <div className="stat-label">Failed</div>
                <div className={`stat-value ${result.stats?.failed > 0 ? "danger" : "success"}`}>
                  {result.stats?.failed ?? 0}
                </div>
              </div>
            </div>
          </div>

          {/* Download button */}
          <div className="form-actions section">
            <button
              className="btn btn-primary"
              onClick={downloadSubmission}
            >
              <Download size={16} /> Download submission.json
            </button>
          </div>

          {result.stats && (
            <div className="card section">
              <h3 className="section-title">Detailed Stats</h3>
              <StatsPanel stats={result.stats} />
            </div>
          )}

          <div className="card section">
            <h3 className="section-title">Assignments</h3>
            <AssignmentsTable assignments={result.assignments} />
          </div>
        </>
      )}
    </div>
  );
}
