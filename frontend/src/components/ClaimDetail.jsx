import { categoryLabel } from "../categories";

export default function ClaimDetail({ claim, isLoading, error }) {
  if (isLoading) {
    return (
      <section className="panel">
        <h2>Claim detail</h2>
        <p className="empty-state">Loading claim detail...</p>
      </section>
    );
  }

  if (error) {
    return (
      <section className="panel">
        <h2>Claim detail</h2>
        <div className="error-banner" role="alert">
          {error}
        </div>
      </section>
    );
  }

  if (!claim) {
    return (
      <section className="panel">
        <h2>Claim detail</h2>
        <p className="empty-state">Select a claim to see flags and summary.</p>
      </section>
    );
  }

  const flags = Array.isArray(claim.flags) ? claim.flags : [];
  const summary = (claim.ai_summary || "").trim();

  return (
    <section className="panel">
      <h2>Claim detail</h2>
      <dl className="profile-grid">
        <dt>Merchant</dt>
        <dd>{claim.merchant}</dd>
        <dt>Date</dt>
        <dd>{claim.expense_date}</dd>
        <dt>Amount</dt>
        <dd>
          {claim.currency} {claim.amount}
        </dd>
        <dt>Type</dt>
        <dd>{categoryLabel(claim.category)}</dd>
        <dt>No. of people</dt>
        <dd>{claim.no_of_people || 1}</dd>
        {claim.description ? (
          <>
            <dt>Description</dt>
            <dd>{claim.description}</dd>
          </>
        ) : null}
        <dt>Status</dt>
        <dd>{claim.status}</dd>
        <dt>Score</dt>
        <dd>{claim.risk_score}</dd>
        <dt>Receipt parse</dt>
        <dd>{claim.parse_status || "PARSED"}</dd>
        {claim.parsed_merchant ? (
          <>
            <dt>Receipt merchant</dt>
            <dd>{claim.parsed_merchant}</dd>
            <dt>Receipt date</dt>
            <dd>{claim.parsed_expense_date}</dd>
            <dt>Receipt amount</dt>
            <dd>
              {claim.currency} {claim.parsed_amount}
            </dd>
            <dt>Receipt type</dt>
            <dd>{categoryLabel(claim.parsed_category)}</dd>
          </>
        ) : null}
        {claim.raw_text ? (
          <>
            <dt>Raw text</dt>
            <dd>{claim.raw_text}</dd>
          </>
        ) : null}
      </dl>

      <h3>Flags</h3>
      {flags.length === 0 ? (
        <p className="empty-state">No flags</p>
      ) : (
        <ul className="flag-list">
          {flags.map((flag) => (
            <li key={`${flag.rule_code}-${flag.message}`}>
              <strong>{flag.rule_code}</strong> · {flag.severity}
              <div>{flag.message}</div>
            </li>
          ))}
        </ul>
      )}

      <h3>Summary</h3>
      <p className={summary ? "summary-text" : "empty-state"}>
        {summary || "No summary"}
      </p>
    </section>
  );
}
