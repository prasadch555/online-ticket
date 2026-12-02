"""PDF ticket generation using ReportLab."""

import io
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas


def generate_ticket_pdf(booking: dict, payment: dict | None = None) -> bytes:
    """Build a polished e-ticket PDF in memory and return raw bytes."""
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4

    # Header Banner
    c.setFillColor(colors.HexColor("#0B4F8A"))
    c.rect(0, height - 34 * mm, width, 34 * mm, fill=1, stroke=0)

    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 20)
    c.drawString(20 * mm, height - 16 * mm, "VoyageHub Travel E-Ticket")
    c.setFont("Helvetica", 10)
    c.drawString(20 * mm, height - 23 * mm, "Multi-Mode Travel Booking & Management System")

    # Booking ID Badge
    c.setFillColor(colors.HexColor("#E8F3FC"))
    c.roundRect(width - 75 * mm, height - 26 * mm, 57 * mm, 16 * mm, 3 * mm, fill=1, stroke=0)
    c.setFillColor(colors.HexColor("#0B4F8A"))
    c.setFont("Helvetica-Bold", 9)
    c.drawString(width - 72 * mm, height - 15 * mm, "BOOKING ID")
    c.setFont("Helvetica-Bold", 11)
    c.drawString(width - 72 * mm, height - 21 * mm, str(booking.get("booking_id", "")))

    y = height - 46 * mm

    def section_header(title: str):
        nonlocal y
        c.setFillColor(colors.HexColor("#F1F6FA"))
        c.rect(18 * mm, y - 6 * mm, width - 36 * mm, 7 * mm, fill=1, stroke=0)
        c.setFillColor(colors.HexColor("#0B4F8A"))
        c.setFont("Helvetica-Bold", 11)
        c.drawString(21 * mm, y - 4 * mm, title)
        y -= 11 * mm

    def row(label: str, value: str):
        nonlocal y
        c.setFillColor(colors.HexColor("#4B5563"))
        c.setFont("Helvetica-Bold", 10)
        c.drawString(21 * mm, y, f"{label}:")
        c.setFillColor(colors.HexColor("#111827"))
        c.setFont("Helvetica", 10)
        c.drawString(65 * mm, y, str(value or "-"))
        y -= 6.5 * mm

    # Booking Overview
    section_header("Booking & Status Summary")
    row("Booking ID", booking.get("booking_id", ""))
    row("Service Type", str(booking.get("service_type", "")).upper())
    row("Travel Provider", booking.get("provider_name", ""))
    row("Booking Status", booking.get("booking_status", ""))
    row("Payment Status", booking.get("payment_status", ""))
    row("Primary Account", f"{booking.get('passenger_name', '')} ({booking.get('passenger_email', '')})")
    y -= 3 * mm

    # Journey / Stay Details
    jd = booking.get("journey_details") or {}
    section_header("Journey / Reservation Details")
    if booking.get("service_type") == "hotel":
        row("Destination", jd.get("destination", ""))
        row("Location", jd.get("location", ""))
        row("Check-In", jd.get("check_in", ""))
        row("Check-Out", jd.get("check_out", ""))
        row("Nights / Rooms", f"{jd.get('nights', 1)} night(s), {jd.get('rooms_count', 1)} room(s)")
        row("Room Type", jd.get("room_type", ""))
    else:
        row("Route", f"{jd.get('from', '')} -> {jd.get('to', '')}")
        row("Journey Date", jd.get("date", ""))
        if jd.get("return_date"):
            row("Return Date", jd.get("return_date", ""))
        row("Departure / Arrival", f"{jd.get('departure_time', '')} - {jd.get('arrival_time', '')}")
        row("Duration", jd.get("duration", ""))
        if jd.get("travel_class"):
            row("Class / Cabin", jd.get("travel_class", ""))
        if jd.get("boarding_point"):
            row("Boarding Point", jd.get("boarding_point", ""))
        if jd.get("dropping_point"):
            row("Dropping Point", jd.get("dropping_point", ""))

    row("Selected Seats / Rooms", ", ".join(booking.get("selected_items") or []))
    y -= 3 * mm

    # Passenger List
    section_header("Passenger / Guest List")
    for idx, p in enumerate(booking.get("passengers") or [], start=1):
        details = f"{idx}. {p.get('name', 'Guest')}"
        if p.get("age"):
            details += f" | Age: {p.get('age')}"
        if p.get("gender"):
            details += f" | {p.get('gender')}"
        if p.get("phone"):
            details += f" | Phone: {p.get('phone')}"
        c.setFillColor(colors.HexColor("#111827"))
        c.setFont("Helvetica", 10)
        c.drawString(21 * mm, y, details)
        y -= 6 * mm
    y -= 3 * mm

    # Payment Summary
    section_header("Payment Breakdown")
    row("Total Fare", f"INR {float(booking.get('total_amount', 0)):,.2f}")
    row("Payment Method", booking.get("payment_method") or (payment.get("payment_method") if payment else "Pending"))
    row("Transaction ID", booking.get("payment_id") or (payment.get("transaction_id") if payment else "N/A"))
    gateway_mode = booking.get("gateway_mode") or (payment.get("gateway_mode") if payment else "simulated_demo")
    mode_label = (
        "Simulated Demonstration Mode (Not a live payment)"
        if gateway_mode == "simulated_demo"
        else f"Gateway Test Mode ({gateway_mode})"
    )
    row("Payment Mode", mode_label)

    # Demonstration inventory disclaimer
    y -= 6 * mm
    c.setStrokeColor(colors.HexColor("#D1D5DB"))
    c.line(18 * mm, y, width - 18 * mm, y)
    y -= 7 * mm
    c.setFillColor(colors.HexColor("#6B7280"))
    c.setFont("Helvetica-Oblique", 8.5)
    c.drawString(
        20 * mm,
        y,
        "Notice: Generated by VoyageHub Multi-Mode Travel System. Sample inventory and simulated payments",
    )
    y -= 4.5 * mm
    c.drawString(
        20 * mm,
        y,
        "are clearly marked for demonstration unless live provider/gateway credentials are configured.",
    )

    c.showPage()
    c.save()
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
