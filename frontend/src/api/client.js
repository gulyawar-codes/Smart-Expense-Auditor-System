export class ApiError extends Error {
  constructor(status, message, data = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.data = data;
  }
}

function getApiBaseUrl() {
  const raw = import.meta.env.VITE_API_BASE_URL;
  const trimmed = typeof raw === "string" ? raw.trim().replace(/\/+$/, "") : "";
  if (!trimmed) {
    throw new ApiError(
      0,
      "Cannot reach the API: VITE_API_BASE_URL is not configured.",
    );
  }
  return trimmed;
}

async function parseJsonSafely(response) {
  try {
    return await response.json();
  } catch {
    return null;
  }
}

export async function login(email) {
  const baseUrl = getApiBaseUrl();

  let response;
  try {
    response = await fetch(`${baseUrl}/api/auth/login`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ email }),
    });
  } catch {
    throw new ApiError(0, "Cannot reach the API");
  }

  const data = await parseJsonSafely(response);

  if (!response.ok) {
    const message =
      typeof data?.detail === "string"
        ? data.detail
        : "Login failed. Try again.";
    throw new ApiError(response.status, message, data);
  }

  return data;
}

function readErrorMessage(data, fallback) {
  if (typeof data?.detail === "string" && data.detail.trim()) {
    return data.detail;
  }
  return fallback;
}

async function requestJson(path, options = {}) {
  const baseUrl = getApiBaseUrl();

  let response;
  try {
    response = await fetch(`${baseUrl}${path}`, options);
  } catch {
    throw new ApiError(0, "Cannot reach the API");
  }

  const data = await parseJsonSafely(response);
  if (!response.ok) {
    throw new ApiError(
      response.status,
      readErrorMessage(data, "Request failed. Try again."),
      data,
    );
  }
  return data;
}

export async function submitClaimText(employeeId, rawText) {
  return requestJson("/api/claims", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      employee_id: employeeId,
      raw_text: rawText,
    }),
  });
}

export async function submitClaimFile(employeeId, file) {
  const formData = new FormData();
  formData.append("employee_id", String(employeeId));
  formData.append("receipt_file", file);
  return requestJson("/api/claims", {
    method: "POST",
    body: formData,
  });
}

export async function listClaims(employeeId, viewerId) {
  const params = new URLSearchParams({
    employee_id: String(employeeId),
    viewer_id: String(viewerId),
  });
  return requestJson(`/api/claims?${params.toString()}`);
}

export async function getClaim(claimId, viewerId) {
  const params = new URLSearchParams({
    viewer_id: String(viewerId),
  });
  return requestJson(`/api/claims/${claimId}?${params.toString()}`);
}

export async function listFlaggedClaims(viewerId) {
  const params = new URLSearchParams({
    status: "FLAGGED_FOR_AUDIT",
    viewer_id: String(viewerId),
  });
  return requestJson(`/api/claims?${params.toString()}`);
}

export async function reviewClaim(claimId, managerId, decision, note) {
  return requestJson(`/api/claims/${claimId}/review`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      manager_id: managerId,
      decision,
      note,
    }),
  });
}

export async function getAuditLog(claimId, viewerId) {
  const params = new URLSearchParams({
    viewer_id: String(viewerId),
  });
  return requestJson(`/api/claims/${claimId}/audit-log?${params.toString()}`);
}
