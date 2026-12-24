import { useNavigate } from "react-router-dom";

import { clearSession, loadSession } from "../auth/session";

export default function ManagerHome() {
  const navigate = useNavigate();
  const user = loadSession();

  function handleLogout() {
    clearSession();
    navigate("/login", { replace: true });
  }

  return (
    <main className="page-shell">
      <section className="card">
        <span className="badge badge-manager">MANAGER</span>
        <h1>{user?.name}</h1>
        <p className="subtitle">Manager workspace shell</p>

        <dl className="profile-grid">
          <dt>Name</dt>
          <dd>{user?.name}</dd>
          <dt>Email</dt>
          <dd>{user?.email}</dd>
          <dt>Grade</dt>
          <dd>{user?.grade}</dd>
          <dt>Department</dt>
          <dd>{user?.department}</dd>
        </dl>

        <button className="btn btn-secondary" type="button" onClick={handleLogout}>
          Log out
        </button>
      </section>
    </main>
  );
}
