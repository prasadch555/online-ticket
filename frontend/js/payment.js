/**
 * Payment checkout workflow: gateway status, method selection, order creation & verification.
 */
document.addEventListener("DOMContentLoaded", async () => {
  const user = await VHAuth.hydrateSession("bookings");
  if (!user || user.role !== "passenger") {
    window.location.href = "/login.html";
    return;
  }

  const bookingId = VHApi.getParam("booking_id");
  if (!bookingId) {
    window.location.href = "/bookings.html";
    return;
  }

  let selectedMethod = "UPI";
  let gatewayInfo = null;
  let booking = null;

  try {
    gatewayInfo = await VHApi.request("/api/payments/gateway-status");
    const banner = document.getElementById("gatewayNoticeBanner");
    if (gatewayInfo.is_simulated) {
      banner.className = "alert alert-warning small mb-4";
      banner.innerHTML = `<i class="bi bi-exclamation-triangle-fill me-2"></i><strong>${VHApi.escapeHtml(
        gatewayInfo.label
      )}:</strong> Real gateway API credentials are not configured in <code>.env</code>. Payments run in simulated demonstration mode and do not charge real money.`;
      document.getElementById("simOutcomeBox").classList.remove("d-none");
    } else {
      banner.className = "alert alert-info small mb-4";
      banner.innerHTML = `<i class="bi bi-shield-lock-fill me-2"></i><strong>${VHApi.escapeHtml(
        gatewayInfo.label
      )} Active:</strong> Gateway test credentials detected.`;
    }

    const detail = await VHApi.request(`/api/bookings/${encodeURIComponent(bookingId)}`);
    booking = detail.booking;
    if (booking.booking_status === "Confirmed") {
      window.location.href = `/confirmation.html?booking_id=${encodeURIComponent(bookingId)}`;
      return;
    }

    const jd = booking.journey_details || {};
    const routeLine =
      booking.service_type === "hotel"
        ? `${VHApi.escapeHtml(jd.destination)} (${jd.check_in} to ${jd.check_out})`
        : `${VHApi.escapeHtml(jd.from)} &rarr; ${VHApi.escapeHtml(jd.to)} (${VHApi.escapeHtml(jd.date)})`;

    document.getElementById("bookingReviewBox").innerHTML = `
      <div class="d-grid gap-2">
        <div><strong>Booking ID:</strong> <span class="text-primary fw-bold">${VHApi.escapeHtml(booking.booking_id)}</span></div>
        <div><strong>Service:</strong> <span class="text-uppercase badge bg-primary-subtle text-primary">${VHApi.escapeHtml(booking.service_type)}</span></div>
        <div><strong>Provider:</strong> ${VHApi.escapeHtml(booking.provider_name)}</div>
        <div><strong>Journey / Stay:</strong> ${routeLine}</div>
        <div><strong>Seats / Rooms:</strong> ${VHApi.escapeHtml((booking.selected_items || []).join(", "))}</div>
        <div><strong>Passengers / Guests:</strong> ${(booking.passengers || []).map((p) => VHApi.escapeHtml(p.name)).join(", ")}</div>
        <hr/>
        <div class="d-flex justify-content-between align-items-center fs-5 fw-bold text-dark">
          <span>Total Payable</span>
          <span class="text-primary">${VHApi.formatINR(booking.total_amount)}</span>
        </div>
      </div>
    `;
    document.getElementById("payNowBtn").textContent = `Pay ${VHApi.formatINR(booking.total_amount)} (${
      gatewayInfo.is_simulated ? "Simulated Demo" : "Test Mode"
    })`;
  } catch (err) {
    document.getElementById("paymentError").textContent = err.message;
    document.getElementById("paymentError").classList.remove("d-none");
  }

  document.querySelectorAll(".method-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".method-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      selectedMethod = btn.dataset.method;

      document.getElementById("upiFields").classList.toggle(
        "d-none",
        !["UPI", "Google Pay", "PhonePe"].includes(selectedMethod)
      );
      document.getElementById("cardFields").classList.toggle(
        "d-none",
        !["Debit Card", "Credit Card"].includes(selectedMethod)
      );
      document.getElementById("netBankingFields").classList.toggle("d-none", selectedMethod !== "Net Banking");
    });
  });

  document.getElementById("paymentForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const errBox = document.getElementById("paymentError");
    errBox.classList.add("d-none");

    if (["UPI", "Google Pay", "PhonePe"].includes(selectedMethod)) {
      const upi = document.getElementById("payUpiId").value.trim();
      if (!upi.includes("@")) {
        errBox.textContent = "Please enter a valid UPI ID (e.g. name@upi).";
        errBox.classList.remove("d-none");
        return;
      }
    }
    if (["Debit Card", "Credit Card"].includes(selectedMethod)) {
      const num = document.getElementById("payCardNumber").value.replace(/\s+/g, "");
      if (num.length < 12) {
        errBox.textContent = "Please enter a valid 12-16 digit card number.";
        errBox.classList.remove("d-none");
        return;
      }
    }

    try {
      const orderRes = await VHApi.request("/api/payments/create-order", {
        method: "POST",
        body: { booking_id: bookingId, payment_method: selectedMethod },
      });

      const verifyRes = await VHApi.request("/api/payments/verify", {
        method: "POST",
        body: {
          booking_id: bookingId,
          order_id: orderRes.order.order_id,
          gateway: orderRes.order.gateway,
          payment_method: selectedMethod,
          upi_id: document.getElementById("payUpiId").value.trim(),
          card_number: document.getElementById("payCardNumber").value.trim(),
          bank_name: document.getElementById("payBankName").value,
          simulate_outcome: document.getElementById("simOutcomeSelect").value,
        },
      });

      window.location.href = `/confirmation.html?booking_id=${encodeURIComponent(verifyRes.booking.booking_id)}`;
    } catch (err) {
      errBox.textContent = err.message;
      errBox.classList.remove("d-none");
    }
  });
});
