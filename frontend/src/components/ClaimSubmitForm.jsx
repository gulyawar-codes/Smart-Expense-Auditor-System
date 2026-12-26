import { useState } from "react";

import { REIMBURSEMENT_CATEGORIES } from "../categories";

const ACCEPTED_FILE_TYPES = ".jpg,.jpeg,.png,.webp,.pdf";

const EMPTY_CLAIM = {
  merchant: "",
  expense_date: "",
  amount: "",
  category: "MISC",
  no_of_people: "1",
  description: "",
};

export default function ClaimSubmitForm({
  isSubmitting,
  isParsing,
  parseWarning,
  receiptId,
  onParseFile,
  onSubmitClaim,
}) {
  const [file, setFile] = useState(null);
  const [fileInputKey, setFileInputKey] = useState(0);
  const [claim, setClaim] = useState(EMPTY_CLAIM);
  const [localError, setLocalError] = useState("");

  const busy = isSubmitting || isParsing;
  const canSubmit = Boolean(receiptId);

  function updateClaim(field, value) {
    setClaim((current) => ({ ...current, [field]: value }));
  }

  function applyParseResult(result) {
    const extracted = result?.extracted;
    setClaim({
      merchant: extracted?.merchant || "",
      expense_date: extracted?.expense_date || "",
      amount: extracted?.amount || "",
      category: extracted?.category || "MISC",
      no_of_people: "1",
      description: "",
    });
  }

  async function handleParse(event) {
    event.preventDefault();
    setLocalError("");

    if (!file) {
      setLocalError("Attach a receipt file before reading the receipt.");
      return;
    }
    const result = await onParseFile(file);
    if (result) {
      applyParseResult(result);
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setLocalError("");

    if (!receiptId) {
      setLocalError("Read the receipt before submitting.");
      return;
    }
    if (!claim.merchant.trim() || !claim.expense_date || !claim.amount || !claim.category) {
      setLocalError("Fill merchant, date, amount, and category before submitting.");
      return;
    }
    const people = Number(claim.no_of_people);
    if (!Number.isInteger(people) || people < 1) {
      setLocalError("No. of people must be at least 1.");
      return;
    }

    const submitted = await onSubmitClaim({
      receipt_id: receiptId,
      merchant: claim.merchant.trim(),
      expense_date: claim.expense_date,
      amount: claim.amount,
      category: claim.category,
      no_of_people: people,
      description: claim.description.trim(),
    });
    if (submitted) {
      setFile(null);
      setFileInputKey((current) => current + 1);
      setClaim(EMPTY_CLAIM);
    }
  }

  return (
    <section className="panel">
      <h2>Submit a claim</h2>
      <p className="hint-inline">
        Attach a receipt PDF or image. If the file cannot be read, enter the claim details
        manually.
      </p>

      {localError && (
        <div className="error-banner" role="alert">
          {localError}
        </div>
      )}
      {parseWarning && (
        <div className="warning-banner" role="status">
          {parseWarning}
        </div>
      )}

      <form onSubmit={handleParse}>
        <div className="field">
          <label htmlFor="receipt-file">Receipt file</label>
          <input
            key={fileInputKey}
            id="receipt-file"
            name="receipt_file"
            type="file"
            accept={ACCEPTED_FILE_TYPES}
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
            disabled={busy}
          />
        </div>

        <button className="btn" type="submit" disabled={busy}>
          {isParsing ? "Reading receipt..." : "Read receipt"}
        </button>
      </form>

      {canSubmit && (
        <form className="claim-fields" onSubmit={handleSubmit}>
          <div className="field">
            <label htmlFor="merchant">Merchant</label>
            <input
              id="merchant"
              value={claim.merchant}
              onChange={(event) => updateClaim("merchant", event.target.value)}
              disabled={busy}
            />
          </div>
          <div className="field">
            <label htmlFor="expense-date">Date</label>
            <input
              id="expense-date"
              type="date"
              value={claim.expense_date}
              onChange={(event) => updateClaim("expense_date", event.target.value)}
              disabled={busy}
            />
          </div>
          <div className="field">
            <label htmlFor="amount">Amount</label>
            <input
              id="amount"
              inputMode="decimal"
              value={claim.amount}
              onChange={(event) => updateClaim("amount", event.target.value)}
              disabled={busy}
            />
          </div>
          <div className="field">
            <label htmlFor="category">Type of reimbursement</label>
            <select
              id="category"
              value={claim.category}
              onChange={(event) => updateClaim("category", event.target.value)}
              disabled={busy}
            >
              {REIMBURSEMENT_CATEGORIES.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </select>
          </div>
          <div className="field">
            <label htmlFor="no-of-people">No. of people</label>
            <input
              id="no-of-people"
              type="number"
              min="1"
              step="1"
              value={claim.no_of_people}
              onChange={(event) => updateClaim("no_of_people", event.target.value)}
              disabled={busy}
            />
          </div>
          <div className="field">
            <label htmlFor="description">Description (optional)</label>
            <textarea
              id="description"
              rows={3}
              value={claim.description}
              onChange={(event) => updateClaim("description", event.target.value)}
              disabled={busy}
            />
          </div>
          <button className="btn" type="submit" disabled={busy}>
            {isSubmitting ? "Submitting..." : "Submit claim"}
          </button>
        </form>
      )}
    </section>
  );
}
