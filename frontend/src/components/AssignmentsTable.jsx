const channelBadgeClass = {
  Channel_F: "badge-channel-f",
  Channel_S: "badge-channel-s",
  Channel_B: "badge-channel-b",
};

const channelShortLabel = {
  Channel_F: "FAST",
  Channel_S: "STD",
  Channel_B: "BULK",
};

export default function AssignmentsTable({ assignments }) {
  if (!assignments || assignments.length === 0) return null;

  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>TX ID</th>
            <th>Channel</th>
            <th>Start Time</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          {assignments.map((a) => (
            <tr key={a.tx_id}>
              <td style={{ fontWeight: 600, color: "var(--text-primary)" }}>
                {a.tx_id}
              </td>
              <td>
                {a.channel_id ? (
                  <span className={`badge ${channelBadgeClass[a.channel_id] || ""}`}>
                    {channelShortLabel[a.channel_id] || a.channel_id}
                  </span>
                ) : (
                  <span className="badge badge-danger">—</span>
                )}
              </td>
              <td>
                {a.start_time !== null && a.start_time !== undefined
                  ? `t=${a.start_time}`
                  : "—"}
              </td>
              <td>
                {a.failed ? (
                  <span className="badge badge-danger">Failed</span>
                ) : (
                  <span className="badge badge-success">Scheduled</span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
