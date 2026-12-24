function formatTimestamp(value) {
  if (!value) {
    return "";
  }
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return String(value);
  }
  return parsed.toLocaleString();
}

export default function AuditLog({ entries, isLoading, error }) {
  if (isLoading) {
    return (
      <section className="panel">
        <h2>Audit history</h2>
        <p className="empty-state">Loading audit history...</p>
      </section>
    );
  }

  if (error) {
    return (
      <section className="panel">
        <h2>Audit history</h2>
        <div className="error-banner" role="alert">
          {error}
        </div>
      </section>
    );
  }

  if (!entries) {
    return (
      <section className="panel">
        <h2>Audit history</h2>
        <p className="empty-state">Select a claim to view audit history.</p>
      </section>
    );
  }

  if (!entries.length) {
    return (
      <section className="panel">
        <h2>Audit history</h2>
        <p className="empty-state">No audit history yet.</p>
      </section>
    );
  }

  return (
    <section className="panel">
      <h2>Audit history</h2>
      <ol className="audit-timeline">
        {entries.map((entry) => (
          <li key={entry.id}>
            <div className="audit-time">{formatTimestamp(entry.timestamp)}</div>
            <div>
              <strong>{entry.actor_name || "Unknown actor"}</strong>
              {" · "}
              {entry.from_status || "—"} → {entry.to_status}
            </div>
            {entry.note ? <div className="audit-note">{entry.note}</div> : null}
          </li>
        ))}
      </ol>
    </section>
  );
}
