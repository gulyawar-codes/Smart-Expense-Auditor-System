import { Navigate } from "react-router-dom";

import { clearSession, getHomePathForRole, loadSession } from "../auth/session";

export default function ProtectedRoute({ allowedRole, children }) {
  const session = loadSession();

  if (!session) {
    return <Navigate to="/login" replace />;
  }

  if (session.role !== allowedRole) {
    const ownHome = getHomePathForRole(session.role);
    if (!ownHome) {
      clearSession();
      return <Navigate to="/login" replace />;
    }
    return <Navigate to={ownHome} replace />;
  }

  return children;
}
