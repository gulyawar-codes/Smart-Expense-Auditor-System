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
