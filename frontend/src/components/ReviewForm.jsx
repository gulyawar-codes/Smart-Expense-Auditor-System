import { useEffect, useState } from "react";

export default function ReviewForm({
  claim,
  managerId,
  isSubmitting,
  error,
  onReview,
}) {
  const [note, setNote] = useState("");
  const trimmedNote = note.trim();
  const isOwnClaim = Boolean(claim) && claim.employee_id === managerId;
  const isDecided = Boolean(claim) && claim.status !== "FLAGGED_FOR_AUDIT";
  const formLocked = isOwnClaim || isDecided;
  const buttonsDisabled = !trimmedNote || isSubmitting || formLocked || !claim;

  useEffect(() => {
    setNote("");
  }, [claim?.id]);

  async function handleDecision(decision) {
    if (buttonsDisabled) {
      return;
    }
    const succeeded = await onReview(decision, trimmedNote);
    if (succeeded) {
      setNote("");
    }
  }

  if (!claim) {
    return (
      <section className="panel">
        <h2>Review</h2>
        <p className="empty-state">Select a flagged claim to approve or reject.</p>
      </section>
    );
  }

  return (
    <section className="panel">
      <h2>Review</h2>
      {isOwnClaim && (
        <div className="error-banner" role="alert">
          You cannot review your own claim
        </div>
      )}
      {isDecided && !isOwnClaim && (
        <p className="empty-state">This claim was already decided.</p>
      )}
      {error && (
        <div className="error-banner" role="alert">
          {error}
        </div>
      )}
      <div className="field">
        <label htmlFor="review-note">Note</label>
        <textarea
          id="review-note"
          name="note"
          rows={3}
          value={note}
          onChange={(event) => setNote(event.target.value)}
          disabled={isSubmitting || formLocked}
        />
      </div>
      <div className="review-actions">
        <button
          className="btn"
          type="button"
          disabled={buttonsDisabled}
          onClick={() => handleDecision("APPROVE")}
        >
          {isSubmitting ? "Saving..." : "Approve"}
        </button>
        <button
          className="btn btn-reject"
          type="button"
          disabled={buttonsDisabled}
          onClick={() => handleDecision("REJECT")}
        >
          {isSubmitting ? "Saving..." : "Reject"}
        </button>
      </div>
    </section>
  );
}
