import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import {
  ApiError,
  getClaim,
  listClaims,
  parseReceiptFile,
  submitClaim,
} from "../api/client";
import { clearSession, loadSession } from "../auth/session";
import ClaimDetail from "../components/ClaimDetail";
import ClaimList from "../components/ClaimList";
import ClaimSubmitForm from "../components/ClaimSubmitForm";

function errorMessage(err) {
  if (err instanceof ApiError) {
    if (err.status === 0) {
      return "Cannot reach the API";
    }
    return err.message || "Request failed. Try again.";
  }
  return "Cannot reach the API";
}

export default function EmployeeHome() {
  const navigate = useNavigate();
  const user = loadSession();
  const [claims, setClaims] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [listError, setListError] = useState("");
  const [submitError, setSubmitError] = useState("");
  const [detailError, setDetailError] = useState("");
  const [submitResult, setSubmitResult] = useState(null);
  const [parseWarning, setParseWarning] = useState("");
  const [receiptId, setReceiptId] = useState(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isParsing, setIsParsing] = useState(false);
  const [isDetailLoading, setIsDetailLoading] = useState(false);

  async function loadClaims() {
    if (!user?.id) {
      return;
    }
    try {
      const rows = await listClaims(user.id, user.id);
      setClaims(Array.isArray(rows) ? rows : []);
      setListError("");
    } catch (err) {
      setListError(errorMessage(err));
    }
  }

  useEffect(() => {
    loadClaims();
  }, [user?.id]);

  function handleLogout() {
    clearSession();
    navigate("/login", { replace: true });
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
      setSubmitError(errorMessage(err));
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
      setSubmitResult(created);
      setReceiptId(null);
      setParseWarning("");
      await loadClaims();
      await handleSelectClaim(created.id);
      return true;
    } catch (err) {
      setSubmitError(errorMessage(err));
      return false;
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleSelectClaim(claimId) {
    setSelectedId(claimId);
    setIsDetailLoading(true);
    setDetailError("");
    try {
      const loaded = await getClaim(claimId, user.id);
      setDetail(loaded);
    } catch (err) {
      setDetail(null);
      setDetailError(errorMessage(err));
    } finally {
      setIsDetailLoading(false);
    }
  }

  return (
    <main className="page-shell employee-shell">
      <section className="card card-wide">
        <div className="page-header">
          <div>
            <span className="badge">EMPLOYEE</span>
            <h1>{user?.name}</h1>
            <p className="subtitle">Upload a receipt, confirm the claim fields, and submit.</p>
          </div>
          <button className="btn btn-secondary btn-inline" type="button" onClick={handleLogout}>
            Log out
          </button>
        </div>

        {listError && (
          <div className="error-banner" role="alert">
            {listError}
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
        <ClaimList claims={claims} selectedId={selectedId} onSelect={handleSelectClaim} />
        <ClaimDetail claim={detail} isLoading={isDetailLoading} error={detailError} />
      </section>
    </main>
  );
}
