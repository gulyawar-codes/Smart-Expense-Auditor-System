import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import {
  ApiError,
  getAuditLog,
  getClaim,
  listFlaggedClaims,
  parseReceiptFile,
  reviewClaim,
  submitClaim,
} from "../api/client";
import { clearSession, loadSession } from "../auth/session";
import AuditLog from "../components/AuditLog";
import ClaimDetail from "../components/ClaimDetail";
import ClaimSubmitForm from "../components/ClaimSubmitForm";
import FlaggedQueue from "../components/FlaggedQueue";
import ReviewForm from "../components/ReviewForm";

function errorMessage(err) {
  if (err instanceof ApiError) {
    if (err.status === 0) {
      return "Cannot reach the API";
    }
    if (err.status === 403) {
      return "You cannot view this claim";
    }
    return err.message || "Request failed. Try again.";
  }
  return "Cannot reach the API";
}

function queueErrorMessage(err) {
  if (err instanceof ApiError) {
    if (err.status === 0) {
      return "Cannot reach the API";
    }
    if (err.status === 403) {
      return "You cannot view the flagged queue";
    }
    return err.message || "Request failed. Try again.";
  }
  return "Cannot reach the API";
}

function reviewErrorMessage(err) {
  if (err instanceof ApiError) {
    if (err.status === 0) {
      return "Cannot reach the API";
    }
    if (err.status === 403) {
      return "You cannot review this claim";
    }
    if (err.status === 409) {
      return "This claim was already decided";
    }
    if (err.status === 422) {
      return "A note is required";
    }
    return err.message || "Request failed. Try again.";
  }
  return "Cannot reach the API";
}

function submitErrorMessage(err) {
  if (err instanceof ApiError) {
    if (err.status === 0) {
      return "Cannot reach the API";
    }
    return err.message || "Request failed. Try again.";
  }
  return "Cannot reach the API";
}

export default function ManagerHome() {
  const navigate = useNavigate();
  const user = loadSession();
  const [claims, setClaims] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [auditEntries, setAuditEntries] = useState(null);
  const [queueError, setQueueError] = useState("");
  const [detailError, setDetailError] = useState("");
  const [auditError, setAuditError] = useState("");
  const [reviewError, setReviewError] = useState("");
  const [submitError, setSubmitError] = useState("");
  const [submitResult, setSubmitResult] = useState(null);
  const [parseWarning, setParseWarning] = useState("");
  const [receiptId, setReceiptId] = useState(null);
  const [isParsing, setIsParsing] = useState(false);
  const [isDetailLoading, setIsDetailLoading] = useState(false);
  const [isAuditLoading, setIsAuditLoading] = useState(false);
  const [isReviewing, setIsReviewing] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function loadQueue() {
    if (!user?.id) {
      return;
    }
    try {
      const rows = await listFlaggedClaims(user.id);
      setClaims(Array.isArray(rows) ? rows : []);
      setQueueError("");
    } catch (err) {
      setQueueError(queueErrorMessage(err));
    }
  }

  useEffect(() => {
    loadQueue();
  }, [user?.id]);

  function handleLogout() {
    clearSession();
    navigate("/login", { replace: true });
  }

  async function loadSelectedClaim(claimId) {
    setSelectedId(claimId);
    setIsDetailLoading(true);
    setIsAuditLoading(true);
    setDetailError("");
    setAuditError("");
    setReviewError("");

    const [detailResult, auditResult] = await Promise.allSettled([
      getClaim(claimId, user.id),
      getAuditLog(claimId, user.id),
    ]);

    if (detailResult.status === "fulfilled") {
      setDetail(detailResult.value);
    } else {
      setDetail(null);
      setDetailError(errorMessage(detailResult.reason));
    }

    if (auditResult.status === "fulfilled") {
      setAuditEntries(Array.isArray(auditResult.value) ? auditResult.value : []);
    } else {
      setAuditEntries(null);
      setAuditError(errorMessage(auditResult.reason));
    }

    setIsDetailLoading(false);
    setIsAuditLoading(false);
  }

  async function handleSubmitCreated(created) {
    setSubmitResult(created);
    await loadQueue();
    if (created.status === "FLAGGED_FOR_AUDIT") {
      await loadSelectedClaim(created.id);
    }
  }

  async function handleParseResult(loader) {
    setIsParsing(true);
    setSubmitError("");
    setParseWarning("");
    try {
      const parsed = await loader();
      setReceiptId(parsed.receipt_id);
      setParseWarning(parsed.warning || "");
      return parsed;
    } catch (err) {
      setReceiptId(null);
      setSubmitError(submitErrorMessage(err));
      return null;
    } finally {
      setIsParsing(false);
    }
  }

  async function handleParseFile(file) {
    return handleParseResult(() => parseReceiptFile(user.id, file));
  }

  async function handleSubmitClaim(payload) {
    setIsSubmitting(true);
    setSubmitError("");
    try {
      const created = await submitClaim(user.id, payload);
      setReceiptId(null);
      setParseWarning("");
      await handleSubmitCreated(created);
      return true;
    } catch (err) {
      setSubmitError(submitErrorMessage(err));
      return false;
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleReview(decision, note) {
    if (!selectedId) {
      return false;
    }
    setIsReviewing(true);
    setReviewError("");
    try {
      await reviewClaim(selectedId, user.id, decision, note);
      await loadQueue();
      await loadSelectedClaim(selectedId);
      return true;
    } catch (err) {
      setReviewError(reviewErrorMessage(err));
      if (err instanceof ApiError && err.status === 409) {
        await loadQueue();
      }
      return false;
    } finally {
      setIsReviewing(false);
    }
  }

  return (
    <main className="page-shell employee-shell">
      <section className="card card-wide">
        <div className="page-header">
          <div>
            <span className="badge badge-manager">MANAGER</span>
            <h1>{user?.name}</h1>
            <p className="subtitle">
              Submit your own claims, review flagged claims, and inspect audit history.
            </p>
          </div>
          <div className="header-actions">
            <Link className="btn btn-secondary btn-inline" to="/manager/analytics">
              Analytics
            </Link>
            <button className="btn btn-secondary btn-inline" type="button" onClick={handleLogout}>
              Log out
            </button>
          </div>
        </div>

        {queueError && (
          <div className="error-banner" role="alert">
            {queueError}
          </div>
        )}
        {submitError && (
          <div className="error-banner" role="alert">
            {submitError}
          </div>
        )}
        {submitResult && (
          <div className="success-banner" role="status">
            Claim saved as {submitResult.status} with score {submitResult.risk_score}.
            {submitResult.ai_summary ? ` ${submitResult.ai_summary}` : ""}
          </div>
        )}

        <ClaimSubmitForm
          isSubmitting={isSubmitting}
          isParsing={isParsing}
          parseWarning={parseWarning}
          receiptId={receiptId}
          onParseFile={handleParseFile}
          onSubmitClaim={handleSubmitClaim}
        />
        <FlaggedQueue claims={claims} selectedId={selectedId} onSelect={loadSelectedClaim} />
        <ClaimDetail claim={detail} isLoading={isDetailLoading} error={detailError} />
        <ReviewForm
          claim={detail}
          managerId={user?.id}
          isSubmitting={isReviewing}
          error={reviewError}
          onReview={handleReview}
        />
        <AuditLog entries={auditEntries} isLoading={isAuditLoading} error={auditError} />
      </section>
    </main>
  );
}
