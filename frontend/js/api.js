/**
 * Shared API client, CSRF management, formatting helpers, and toast notifications.
 */
const VHApi = (() => {
  let csrfToken = null;

  async function ensureCsrf() {
    if (csrfToken) return csrfToken;
    const res = await fetch("/api/auth/csrf", { credentials: "same-origin" });
    const data = await res.json();
    csrfToken = data.csrf_token;
    return csrfToken;
  }

  function setCsrf(token) {
    if (token) csrfToken = token;
  }

  async function request(url, options = {}) {
    const method = (options.method || "GET").toUpperCase();
    const headers = { ...(options.headers || {}) };

    if (options.body && !(options.body instanceof FormData)) {
      headers["Content-Type"] = "application/json";
    }

    if (["POST", "PUT", "PATCH", "DELETE"].includes(method)) {
      const token = await ensureCsrf();
      headers["X-CSRF-Token"] = token;
    }

    const response = await fetch(url, {
      ...options,
      method,
      headers,
      credentials: "same-origin",
      body:
        options.body && typeof options.body !== "string" && !(options.body instanceof FormData)
          ? JSON.stringify(options.body)
          : options.body,
    });

    const contentType = response.headers.get("content-type") || "";
    const payload = contentType.includes("application/json") ? await response.json() : await response.text();

    if (!response.ok) {
      const msg = (payload && payload.error) || `Request failed (${response.status})`;
      const err = new Error(msg);
      err.status = response.status;
      err.payload = payload;
      throw err;
    }
    if (payload && payload.csrf_token) {
      csrfToken = payload.csrf_token;
    }
    return payload;
  }

  function formatINR(amount) {
    const num = Number(amount || 0);
    return new Intl.NumberFormat("en-IN", {
      style: "currency",
      currency: "INR",
      maximumFractionDigits: 0,
    }).format(num);
  }

  function todayISO(offsetDays = 0) {
    const d = new Date();
    d.setDate(d.getDate() + offsetDays);
    return d.toISOString().slice(0, 10);
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function showToast(message, type = "primary") {
    let container = document.getElementById("vhToastContainer");
    if (!container) {
      container = document.createElement("div");
      container.id = "vhToastContainer";
      container.className = "toast-container position-fixed bottom-0 end-0 p-3";
      container.style.zIndex = "1080";
      document.body.appendChild(container);
    }
    const bgClass =
      type === "danger"
        ? "text-bg-danger"
        : type === "success"
        ? "text-bg-success"
        : type === "warning"
        ? "text-bg-warning"
        : "text-bg-primary";
    const el = document.createElement("div");
    el.className = `toast align-items-center ${bgClass} border-0`;
    el.setAttribute("role", "alert");
    el.innerHTML = `
      <div class="d-flex">
        <div class="toast-body">${escapeHtml(message)}</div>
        <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
      </div>`;
    container.appendChild(el);
    const toast = new bootstrap.Toast(el, { delay: 3800 });
    toast.show();
    el.addEventListener("hidden.bs.toast", () => el.remove());
  }

  function getParam(name) {
    return new URLSearchParams(window.location.search).get(name) || "";
  }

  return {
    request,
    setCsrf,
    formatINR,
    todayISO,
    escapeHtml,
    showToast,
    getParam,
  };
})();
