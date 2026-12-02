/**
 * Shared Navigation Bar & Footer injection + Session hydration.
 */
const VHAuth = (() => {
  let currentUser = null;

  function renderNavbar(activePage = "") {
    const host = document.getElementById("vhNavbarHost");
    if (!host) return;
    const isActive = (name) => (activePage === name ? "active" : "");

    host.innerHTML = `
      <nav class="navbar navbar-expand-lg vh-navbar sticky-top">
        <div class="container">
          <a class="navbar-brand fs-4" href="/index.html">
            <i class="bi bi-compass-fill text-primary"></i>
            <span>VoyageHub</span>
          </a>
          <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#vhMainNav">
            <span class="navbar-toggler-icon"></span>
          </button>
          <div class="collapse navbar-collapse" id="vhMainNav">
            <ul class="navbar-nav me-auto mb-2 mb-lg-0 ms-lg-3">
              <li class="nav-item"><a class="nav-link ${isActive("home")}" href="/index.html">Home</a></li>
              <li class="nav-item"><a class="nav-link ${isActive("bus")}" href="/bus.html"><i class="bi bi-bus-front me-1"></i>Bus</a></li>
              <li class="nav-item"><a class="nav-link ${isActive("train")}" href="/train.html"><i class="bi bi-train-front me-1"></i>Train</a></li>
              <li class="nav-item"><a class="nav-link ${isActive("flight")}" href="/flight.html"><i class="bi bi-airplane me-1"></i>Flight</a></li>
              <li class="nav-item"><a class="nav-link ${isActive("hotel")}" href="/hotel.html"><i class="bi bi-building me-1"></i>Hotels</a></li>
              <li class="nav-item"><a class="nav-link ${isActive("bookings")}" href="/bookings.html">My Bookings</a></li>
              <li class="nav-item"><a class="nav-link ${isActive("about")}" href="/about.html">About</a></li>
              <li class="nav-item"><a class="nav-link ${isActive("contact")}" href="/contact.html">Contact</a></li>
            </ul>
            <div class="d-flex align-items-center gap-2" id="vhAuthActions">
              <a href="/login.html" class="btn btn-outline-primary btn-sm px-3">Login</a>
              <a href="/register.html" class="btn vh-btn-primary btn-sm px-3">Register</a>
            </div>
          </div>
        </div>
      </nav>
    `;
  }

  function renderFooter() {
    const host = document.getElementById("vhFooterHost");
    if (!host) return;
    host.innerHTML = `
      <footer class="vh-footer">
        <div class="container">
          <div class="row g-4">
            <div class="col-lg-4">
              <h5 class="text-white fw-bold mb-3"><i class="bi bi-compass-fill me-2"></i>VoyageHub</h5>
              <p class="small mb-2">
                Centralized Multi-Mode Travel Booking & Management System for Bus, Train, Flight, and Hotel reservations.
              </p>
              <span class="badge bg-warning text-dark">Demonstration Platform (Sample Inventory)</span>
            </div>
            <div class="col-6 col-lg-2">
              <h6 class="text-white fw-semibold mb-3">Services</h6>
              <ul class="list-unstyled small d-grid gap-2">
                <li><a href="/bus.html">Bus Booking</a></li>
                <li><a href="/train.html">Train Booking</a></li>
                <li><a href="/flight.html">Flight Booking</a></li>
                <li><a href="/hotel.html">Hotel Booking</a></li>
              </ul>
            </div>
            <div class="col-6 col-lg-3">
              <h6 class="text-white fw-semibold mb-3">Account & Support</h6>
              <ul class="list-unstyled small d-grid gap-2">
                <li><a href="/passenger_dashboard.html">Passenger Dashboard</a></li>
                <li><a href="/bookings.html">My Bookings & Tickets</a></li>
                <li><a href="/about.html">About VoyageHub</a></li>
                <li><a href="/contact.html">Contact Support</a></li>
                <li><a href="/admin_login.html">Administrator Portal</a></li>
              </ul>
            </div>
            <div class="col-lg-3">
              <h6 class="text-white fw-semibold mb-3">Contact Us</h6>
              <p class="small mb-1"><i class="bi bi-envelope me-2"></i>support@voyagehub.local</p>
              <p class="small mb-1"><i class="bi bi-telephone me-2"></i>+91 1800-120-4500 (Demo)</p>
              <p class="small mb-0"><i class="bi bi-geo-alt me-2"></i>Bengaluru, India</p>
            </div>
          </div>
          <hr class="border-secondary my-4" />
          <div class="d-flex flex-column flex-md-row justify-content-between small">
            <span>&copy; 2026 VoyageHub Travel Systems. Built with Python Flask & MongoDB.</span>
            <span>All sample schedules & simulated payments are clearly marked for demonstration.</span>
          </div>
        </div>
      </footer>
    `;
  }

  async function hydrateSession(activePage = "") {
    renderNavbar(activePage);
    renderFooter();
    try {
      const res = await VHApi.request("/api/auth/me");
      if (res.csrf_token) VHApi.setCsrf(res.csrf_token);
      currentUser = res.authenticated ? res.user : null;
      updateNavbarActions();
      return currentUser;
    } catch (_err) {
      return null;
    }
  }

  function updateNavbarActions() {
    const actions = document.getElementById("vhAuthActions");
    if (!actions) return;

    if (!currentUser) {
      actions.innerHTML = `
        <a href="/login.html" class="btn btn-outline-primary btn-sm px-3">Login</a>
        <a href="/register.html" class="btn vh-btn-primary btn-sm px-3">Register</a>
        <a href="/admin_login.html" class="btn btn-light btn-sm border" title="Admin Portal"><i class="bi bi-shield-lock"></i></a>
      `;
      return;
    }

    if (currentUser.role === "admin") {
      actions.innerHTML = `
        <a href="/admin_dashboard.html" class="btn btn-outline-primary btn-sm px-3">
          <i class="bi bi-speedometer2 me-1"></i>Admin Panel
        </a>
        <button class="btn btn-danger btn-sm px-3" id="vhLogoutBtn">Logout</button>
      `;
    } else {
      const firstName = VHApi.escapeHtml((currentUser.full_name || "Passenger").split(" ")[0]);
      actions.innerHTML = `
        <div class="dropdown">
          <button class="btn btn-outline-primary btn-sm dropdown-toggle px-3" type="button" data-bs-toggle="dropdown">
            <i class="bi bi-person-circle me-1"></i>${firstName}
          </button>
          <ul class="dropdown-menu dropdown-menu-end shadow-sm">
            <li><a class="dropdown-item" href="/passenger_dashboard.html"><i class="bi bi-grid me-2"></i>Dashboard</a></li>
            <li><a class="dropdown-item" href="/bookings.html"><i class="bi bi-ticket-perforated me-2"></i>My Bookings</a></li>
            <li><a class="dropdown-item" href="/profile.html"><i class="bi bi-person-gear me-2"></i>Profile & Security</a></li>
            <li><hr class="dropdown-divider" /></li>
            <li><button class="dropdown-item text-danger" id="vhLogoutBtn"><i class="bi bi-box-arrow-right me-2"></i>Logout</button></li>
          </ul>
        </div>
      `;
    }

    const logoutBtn = document.getElementById("vhLogoutBtn");
    if (logoutBtn) {
      logoutBtn.addEventListener("click", async () => {
        try {
          await VHApi.request("/api/auth/logout", { method: "POST" });
          window.location.href = "/index.html";
        } catch (err) {
          VHApi.showToast(err.message, "danger");
        }
      });
    }
  }

  function getUser() {
    return currentUser;
  }

  return {
    hydrateSession,
    getUser,
  };
})();
