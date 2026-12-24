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

export async function getMonthlySpend(viewerId, month) {
  const params = new URLSearchParams({
    viewer_id: String(viewerId),
  });
  if (month) {
    params.set("month", month);
  }
  return requestJson(`/api/reports/monthly-spend?${params.toString()}`);
}

export async function getTopFlags(viewerId) {
  const params = new URLSearchParams({
    viewer_id: String(viewerId),
  });
  return requestJson(`/api/reports/top-flags?${params.toString()}`);
}

function filenameFromDisposition(header, fallback) {
  if (!header) {
    return fallback;
  }
  const match = header.match(/filename="([^"]+)"/i);
  return match?.[1] || fallback;
}

export async function downloadReport(reportName, format, viewerId, month) {
  const baseUrl = getApiBaseUrl();
  const params = new URLSearchParams({
    viewer_id: String(viewerId),
    format,
  });
  if (month) {
    params.set("month", month);
  }

  let response;
  try {
    response = await fetch(
      `${baseUrl}/api/reports/${reportName}/export?${params.toString()}`,
    );
  } catch {
    throw new ApiError(0, "Cannot reach the API");
  }

  if (!response.ok) {
    const data = await parseJsonSafely(response);
    throw new ApiError(
      response.status,
      readErrorMessage(data, "Export failed. Try again."),
      data,
    );
  }

  const blob = await response.blob();
  const filename = filenameFromDisposition(
    response.headers.get("Content-Disposition"),
    `${reportName}.${format}`,
  );
  const objectUrl = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(objectUrl);
}
