import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import {
  ApiError,
  downloadReport,
  getMonthlySpend,
  getTopFlags,
} from "../api/client";
import { clearSession, loadSession } from "../auth/session";

const MONTH_PATTERN = /^\d{4}-\d{2}$/;
const EXPORT_FORMATS = [
  { format: "csv", label: "CSV" },
  { format: "xlsx", label: "Excel" },
  { format: "pdf", label: "PDF" },
];

function errorMessage(err) {
  if (err instanceof ApiError) {
    if (err.status === 0) {
      return "Cannot reach the API";
    }
    if (err.status === 403) {
      return "Only a manager can view analytics";
    }
    return err.message || "Request failed. Try again.";
  }
  return "Cannot reach the API";
}

function isValidMonth(value) {
  if (!MONTH_PATTERN.test(value)) {
    return false;
  }
  const month = Number(value.slice(5));
  return month >= 1 && month <= 12;
}

function formatTurnaround(value) {
  if (value === null || value === undefined) {
    return "n/a";
  }
  return String(value);
}

export default function AnalyticsPage() {
  const navigate = useNavigate();
  const user = loadSession();
  const [monthInput, setMonthInput] = useState("");
  const [appliedMonth, setAppliedMonth] = useState("");
  const [spendRows, setSpendRows] = useState([]);
  const [topFlags, setTopFlags] = useState(null);
  const [loadError, setLoadError] = useState("");
  const [exportError, setExportError] = useState("");
  const [monthError, setMonthError] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [downloadingKey, setDownloadingKey] = useState("");

  async function loadReports(month) {
    if (!user?.id) {
      return;
    }
    setIsLoading(true);
    setLoadError("");
    try {
      const [spend, flags] = await Promise.all([
        getMonthlySpend(user.id, month || undefined),
        getTopFlags(user.id),
      ]);
      setSpendRows(Array.isArray(spend?.rows) ? spend.rows : []);
      setTopFlags(flags);
    } catch (err) {
      setSpendRows([]);
      setTopFlags(null);
      setLoadError(errorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }

  useEffect(() => {
    loadReports(appliedMonth);
  }, [user?.id, appliedMonth]);

  function handleLogout() {
    clearSession();
    navigate("/login", { replace: true });
  }

  function handleMonthSubmit(event) {
    event.preventDefault();
    const trimmed = monthInput.trim();
    if (!trimmed) {
      setMonthError("");
      setAppliedMonth("");
      return;
    }
    if (!isValidMonth(trimmed)) {
      setMonthError("Month must be a real calendar month in YYYY-MM format");
      return;
    }
    setMonthError("");
    setAppliedMonth(trimmed);
  }

  async function handleDownload(reportName, format) {
    if (!user?.id) {
      return;
    }
    const key = `${reportName}:${format}`;
    setDownloadingKey(key);
    setExportError("");
    try {
      const month = reportName === "monthly-spend" ? appliedMonth : undefined;
      await downloadReport(reportName, format, user.id, month || undefined);
    } catch (err) {
      setExportError(errorMessage(err));
    } finally {
      setDownloadingKey("");
    }
  }

  const employees = topFlags?.top_flagged_employees || [];
  const rules = topFlags?.most_triggered_rules || [];
  const turnaroundMissing =
    topFlags != null && topFlags.average_turnaround_hours == null;

  return (
    <main className="page-shell employee-shell">
      <section className="card card-wide">
        <div className="page-header">
          <div>
            <span className="badge badge-manager">MANAGER</span>
            <h1>Analytics</h1>
            <p className="subtitle">
              Monthly spend, top flags, and report exports for {user?.name}.
            </p>
          </div>
          <div className="header-actions">
            <Link className="btn btn-secondary btn-inline" to="/manager">
              Back to manager home
            </Link>
            <button className="btn btn-secondary btn-inline" type="button" onClick={handleLogout}>
              Log out
            </button>
          </div>
        </div>

        {isLoading && <p className="empty-state">Loading reports...</p>}
        {loadError && (
          <div className="error-banner" role="alert">
            {loadError}
          </div>
        )}
        {exportError && (
          <div className="error-banner" role="alert">
            {exportError}
          </div>
        )}
        {monthError && (
          <div className="error-banner" role="alert">
            {monthError}
          </div>
        )}

        {!isLoading && !loadError && (
          <>
            <section className="panel">
              <h2>Monthly spend</h2>
              <form className="filter-row" onSubmit={handleMonthSubmit}>
                <div className="field">
                  <label htmlFor="month-filter">Month (YYYY-MM)</label>
                  <input
                    id="month-filter"
                    value={monthInput}
                    onChange={(event) => setMonthInput(event.target.value)}
                    placeholder="2026-12"
                  />
                </div>
                <button className="btn btn-inline" type="submit">
                  Apply filter
                </button>
              </form>
              <div className="export-actions">
                {EXPORT_FORMATS.map((item) => (
                  <button
                    key={`spend-${item.format}`}
                    className="btn btn-secondary btn-inline"
                    type="button"
                    disabled={Boolean(downloadingKey)}
                    onClick={() => handleDownload("monthly-spend", item.format)}
                  >
                    {downloadingKey === `monthly-spend:${item.format}`
                      ? "Downloading..."
                      : item.label}
                  </button>
                ))}
              </div>
              {spendRows.length === 0 ? (
                <p className="empty-state">No approved spend yet</p>
              ) : (
                <div className="table-wrap">
                  <table className="claim-table analytics-table">
                    <thead>
                      <tr>
                        <th>Month</th>
                        <th>Department</th>
                        <th>Category</th>
                        <th>Total</th>
                        <th>Count</th>
                      </tr>
                    </thead>
                    <tbody>
                      {spendRows.map((row) => (
                        <tr key={`${row.month}-${row.department}-${row.category}`}>
                          <td>{row.month}</td>
                          <td>{row.department}</td>
                          <td>{row.category}</td>
                          <td>{row.total_amount}</td>
                          <td>{row.claim_count}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            <section className="panel">
              <h2>Top flags</h2>
              <div className="export-actions">
                {EXPORT_FORMATS.map((item) => (
                  <button
                    key={`flags-${item.format}`}
                    className="btn btn-secondary btn-inline"
                    type="button"
                    disabled={Boolean(downloadingKey)}
                    onClick={() => handleDownload("top-flags", item.format)}
                  >
                    {downloadingKey === `top-flags:${item.format}`
                      ? "Downloading..."
                      : item.label}
                  </button>
                ))}
              </div>

              <h3>Top flagged employees</h3>
              {employees.length === 0 ? (
                <p className="empty-state">No flagged claims yet</p>
              ) : (
                <div className="table-wrap">
                  <table className="claim-table analytics-table">
                    <thead>
                      <tr>
                        <th>Employee</th>
                        <th>Name</th>
                        <th>Department</th>
                        <th>Flagged claims</th>
                      </tr>
                    </thead>
                    <tbody>
                      {employees.map((row) => (
                        <tr key={row.employee_id}>
                          <td>{row.employee_id}</td>
                          <td>{row.name}</td>
                          <td>{row.department}</td>
                          <td>{row.flagged_claim_count}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              <h3>Most triggered rules</h3>
              {rules.length === 0 ? (
                <p className="empty-state">No flagged claims yet</p>
              ) : (
                <div className="table-wrap">
                  <table className="claim-table analytics-table">
                    <thead>
                      <tr>
                        <th>Rule</th>
                        <th>Trigger count</th>
                      </tr>
                    </thead>
                    <tbody>
                      {rules.map((row) => (
                        <tr key={row.rule_code}>
                          <td>{row.rule_code}</td>
                          <td>{row.trigger_count}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              <h3>Approval turnaround</h3>
              {turnaroundMissing ? (
                <p className="empty-state">No decided reviews yet</p>
              ) : null}
              <dl className="profile-grid">
                <dt>Average turnaround hours</dt>
                <dd>{formatTurnaround(topFlags?.average_turnaround_hours)}</dd>
                <dt>Pending review count</dt>
                <dd>{topFlags?.pending_review_count ?? 0}</dd>
                <dt>Decided review count</dt>
                <dd>{topFlags?.decided_review_count ?? 0}</dd>
              </dl>
            </section>
          </>
        )}
      </section>
    </main>
  );
}
