export default function StatsPanel({ stats }) {
  if (!stats) return null;

  const items = [
    { label: "Total Transactions", value: stats.total_transactions, className: "" },
    { label: "Scheduled", value: stats.scheduled, className: "success" },
    { label: "Failed", value: stats.failed, className: stats.failed > 0 ? "danger" : "success" },
    { label: "Total Cost", value: `₹${stats.total_fee_cost?.toFixed(2) ?? "—"}`, className: "accent" },
    { label: "Delay Cost", value: `₹${stats.total_delay_cost?.toFixed(4) ?? "—"}`, className: "" },
    { label: "Failure Cost", value: `₹${stats.total_failure_cost?.toFixed(2) ?? "0"}`, className: stats.total_failure_cost > 0 ? "danger" : "" },
  ];

  return (
    <div className="stats-grid">
      {items.map((item) => (
        <div className="stat-card" key={item.label}>
          <div className="stat-label">{item.label}</div>
          <div className={`stat-value ${item.className}`}>{item.value}</div>
        </div>
      ))}
    </div>
  );
}
