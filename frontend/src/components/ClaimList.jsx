import { categoryLabel } from "../categories";

function formatAmount(amount, currency) {
  return `${currency || "INR"} ${amount}`;
}

export default function ClaimList({ claims, selectedId, onSelect }) {
  if (!claims.length) {
    return (
      <section className="panel">
        <h2>Your claims</h2>
        <p className="empty-state">No claims yet</p>
      </section>
    );
  }

  return (
    <section className="panel">
      <h2>Your claims</h2>
      <div className="table-wrap">
        <table className="claim-table">
          <thead>
            <tr>
              <th>Date</th>
              <th>Merchant</th>
              <th>Amount</th>
              <th>Category</th>
              <th>Status</th>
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
                <td>{claim.expense_date}</td>
                <td>{claim.merchant}</td>
                <td>{formatAmount(claim.amount, claim.currency)}</td>
                <td>{categoryLabel(claim.category)}</td>
                <td>{claim.status}</td>
                <td>{claim.risk_score}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
