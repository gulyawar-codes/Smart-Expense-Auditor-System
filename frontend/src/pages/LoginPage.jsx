import { useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";

import { ApiError, login } from "../api/client";
import { getHomePathForRole, loadSession, saveSession } from "../auth/session";

export default function LoginPage() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  const existingSession = loadSession();
  if (existingSession) {
    const existingHome = getHomePathForRole(existingSession.role);
    if (existingHome) {
      return <Navigate to={existingHome} replace />;
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    const trimmed = email.trim();

    if (!trimmed) {
      setError("Enter a valid email");
      return;
    }

    setError("");
    setIsSubmitting(true);

    try {
      const user = await login(trimmed);
      const targetPath = getHomePathForRole(user?.role);

      if (!targetPath) {
        setError("Login failed. Try again.");
        return;
      }

      saveSession(user);
      navigate(targetPath, { replace: true });
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.status === 404) {
          setError("No employee found for that email");
        } else if (err.status === 422) {
          setError("Enter a valid email");
        } else if (err.status === 0) {
          setError(err.message || "Cannot reach the API");
        } else {
          setError("Login failed. Try again.");
        }
      } else {
        setError("Cannot reach the API");
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <main className="page-shell">
      <section className="card">
        <h1>Smart Expense Auditor</h1>
        <p className="subtitle">Sign in with your company email to continue.</p>

        {error && (
          <div className="error-banner" role="alert">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} noValidate>
          <div className="field">
            <label htmlFor="email">Company email</label>
            <input
              id="email"
              name="email"
              type="email"
              autoComplete="email"
              placeholder="e102@company.com"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              disabled={isSubmitting}
            />
          </div>

          <button className="btn" type="submit" disabled={isSubmitting}>
            {isSubmitting ? "Signing in..." : "Sign in"}
          </button>
        </form>

        <div className="hint">
          Demo accounts: Employee <code>e102@company.com</code> &middot; Manager{" "}
          <code>e201@company.com</code>
        </div>
      </section>
    </main>
  );
}
