export const SESSION_STORAGE_KEY = "expenseAuditor.session";

export const ROLE_HOME_PATHS = {
  EMPLOYEE: "/employee",
  MANAGER: "/manager",
};

export function getHomePathForRole(role) {
  if (typeof role !== "string") {
    return null;
  }
  return ROLE_HOME_PATHS[role] ?? null;
}

function isValidSession(value) {
  return (
    value !== null &&
    typeof value === "object" &&
    !Array.isArray(value) &&
    typeof value.id === "number" &&
    typeof value.email === "string" &&
    getHomePathForRole(value.role) !== null
  );
}

export function saveSession(user) {
  if (!isValidSession(user)) {
    throw new Error("Cannot save invalid session payload.");
  }
  localStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(user));
}

export function loadSession() {
  const raw = localStorage.getItem(SESSION_STORAGE_KEY);
  if (!raw) {
    return null;
  }

  try {
    const parsed = JSON.parse(raw);
    if (!isValidSession(parsed)) {
      clearSession();
      return null;
    }
    return parsed;
  } catch {
    clearSession();
    return null;
  }
}

export function clearSession() {
  localStorage.removeItem(SESSION_STORAGE_KEY);
}
