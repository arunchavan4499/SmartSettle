import { useState, useEffect } from "react";
import { Layers, Zap, Clock, Users } from "lucide-react";
import { fetchChannels } from "../api";

const channelIcons = {
  Channel_F: Zap,
  Channel_S: Clock,
  Channel_B: Users,
};

const channelColors = {
  Channel_F: "var(--channel-f)",
  Channel_S: "var(--channel-s)",
  Channel_B: "var(--channel-b)",
};

const channelDescriptions = {
  Channel_F: "Expensive but fast. Best for urgent, high-value transactions with tight deadlines.",
  Channel_S: "Balanced cost and speed. Good default for mid-priority transactions.",
  Channel_B: "Cheapest option with high capacity. Ideal for low-value, flexible-deadline transactions.",
};

export default function ChannelsPage() {
  const [channels, setChannels] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchChannels()
      .then((data) => {
        setChannels(data.channels);
        setLoading(false);
      })
      .catch((err) => {
        setError(err.message || "Failed to connect to backend. Is the FastAPI server running?");
        setLoading(false);
      });
  }, []);

  if (loading) {
    return (
      <div>
        <div className="page-header">
          <h1>Channels</h1>
          <p>Payment routing channel configuration</p>
        </div>
        <div className="loading-state">
          <div className="spinner" />
          <span>Loading channels...</span>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div>
        <div className="page-header">
          <h1>Channels</h1>
          <p>Payment routing channel configuration</p>
        </div>
        <div className="card">
          <ul className="error-list">
            <li>{error}</li>
          </ul>
        </div>
      </div>
    );
  }

  return (
    <div>
      <div className="page-header">
        <h1>Channels</h1>
        <p>Payment routing channel configuration</p>
      </div>

      <div style={{ display: "grid", gap: 20 }}>
        {Object.entries(channels).map(([id, ch]) => {
          const Icon = channelIcons[id] || Layers;
          const color = channelColors[id] || "var(--accent)";
          return (
            <div className="card" key={id}>
              <div className="card-header">
                <div
                  className="icon"
                  style={{ background: `${color}18`, color }}
                >
                  <Icon size={18} />
                </div>
                <div>
                  <h2 style={{ marginBottom: 0 }}>{id}</h2>
                  <span
                    style={{
                      fontSize: "0.75rem",
                      color: "var(--text-muted)",
                      textTransform: "uppercase",
                      letterSpacing: "0.5px",
                    }}
                  >
                    {ch.label || id}
                  </span>
                </div>
              </div>

              <p
                style={{
                  color: "var(--text-secondary)",
                  fontSize: "0.875rem",
                  marginBottom: 20,
                }}
              >
                {channelDescriptions[id]}
              </p>

              <div className="stats-grid">
                <div className="stat-card">
                  <div className="stat-label">Fee</div>
                  <div className="stat-value" style={{ color }}>
                    ₹{ch.fee.toFixed(2)}
                  </div>
                </div>
                <div className="stat-card">
                  <div className="stat-label">Capacity</div>
                  <div className="stat-value">{ch.capacity}</div>
                  <div
                    style={{
                      fontSize: "0.7rem",
                      color: "var(--text-muted)",
                      marginTop: 2,
                    }}
                  >
                    concurrent txns
                  </div>
                </div>
                <div className="stat-card">
                  <div className="stat-label">Latency</div>
                  <div className="stat-value">{ch.latency}</div>
                  <div
                    style={{
                      fontSize: "0.7rem",
                      color: "var(--text-muted)",
                      marginTop: 2,
                    }}
                  >
                    minutes
                  </div>
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Comparison table */}
      <div className="card" style={{ marginTop: 24 }}>
        <h3 className="section-title">Channel Comparison</h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Channel</th>
                <th>Fee</th>
                <th>Capacity</th>
                <th>Latency</th>
                <th>Cost per ₹10k (0 delay)</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(channels).map(([id, ch]) => (
                <tr key={id}>
                  <td style={{ fontWeight: 600, color: channelColors[id] }}>
                    {id}
                  </td>
                  <td>₹{ch.fee.toFixed(2)}</td>
                  <td>{ch.capacity}</td>
                  <td>{ch.latency} min</td>
                  <td>₹{ch.fee.toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
