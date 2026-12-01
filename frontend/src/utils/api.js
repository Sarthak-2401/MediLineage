let csrfToken = "";

export async function request(path, { method = "GET", body, signal } = {}) {
  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (method !== "GET") headers["X-CSRF-Token"] = csrfToken;

  let response;
  try {
    response = await fetch("/api" + path, {
      method, headers, signal,
      credentials: "same-origin",
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch (error) {
    if (error.name === "AbortError") throw error;
    throw new Error("Could not reach MediLineage. Check the connection and try again.");
  }

  const data = await response.json().catch(() => null);
  if (!response.ok || data === null) {
    if (response.status === 401 && !path.startsWith("/auth/")) {
      window.dispatchEvent(new Event("medilineage-session-expired"));
    }
    throw new Error(data?.error || "MediLineage could not complete this request. Try again.");
  }

  if (data.csrf_token) csrfToken = data.csrf_token;
  return data;
}
