function formatAmount(amount, currency) {
  return `${currency || "INR"} ${amount}`;
}

export default function FlaggedQueue({ claims, selectedId, onSelect }) {
  if (!claims.length) {
    return (
      <section className="panel">
        <h2>Flagged queue</h2>
        <p className="empty-state">No claims waiting for audit</p>
      </section>
    );
  }

  return (
    <section className="panel">
      <h2>Flagged queue</h2>
      <div className="table-wrap">
        <table className="claim-table">
          <thead>
            <tr>
              <th>Claim</th>
              <th>Employee</th>
              <th>Merchant</th>
              <th>Amount</th>
              <th>Date</th>
              <th>Score</th>
            </tr>
          </thead>
          <tbody>
            {claims.map((claim) => (
              <tr
                key={claim.id}
                className={claim.id === selectedId ? "selected" : ""}
                onClick={() => onSelect(claim.id)}
              >
                <td>{claim.id}</td>
                <td>{claim.employee_id}</td>
                <td>{claim.merchant}</td>
                <td>{formatAmount(claim.amount, claim.currency)}</td>
                <td>{claim.expense_date}</td>
                <td>{claim.risk_score}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
