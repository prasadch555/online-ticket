"""Payment gateway integration (test mode when credentials exist, simulated demo mode otherwise)."""

import hashlib
import hmac
import secrets
from datetime import datetime, timezone
from backend.config import Config

SUPPORTED_METHODS = [
    "UPI",
    "Google Pay",
    "PhonePe",
    "Debit Card",
    "Credit Card",
    "Net Banking",
]


def get_gateway_status() -> dict:
    """Return active payment gateway mode and whether real test keys are configured."""
    mode = Config.PAYMENT_GATEWAY_MODE
    has_razorpay = bool(Config.RAZORPAY_KEY_ID and Config.RAZORPAY_KEY_SECRET)
    has_stripe = bool(Config.STRIPE_SECRET_KEY and Config.STRIPE_PUBLISHABLE_KEY)

    if mode == "razorpay" and has_razorpay:
        return {
            "gateway": "razorpay_test",
            "is_live_gateway": True,
            "is_simulated": False,
            "label": "Razorpay Test Mode",
            "razorpay_key_id": Config.RAZORPAY_KEY_ID,
            "supported_methods": SUPPORTED_METHODS,
        }
    if mode == "stripe" and has_stripe:
        return {
            "gateway": "stripe_test",
            "is_live_gateway": True,
            "is_simulated": False,
            "label": "Stripe Test Mode",
            "stripe_publishable_key": Config.STRIPE_PUBLISHABLE_KEY,
            "supported_methods": SUPPORTED_METHODS,
        }
    if mode == "auto":
        if has_razorpay:
            return {
                "gateway": "razorpay_test",
                "is_live_gateway": True,
                "is_simulated": False,
                "label": "Razorpay Test Mode",
                "razorpay_key_id": Config.RAZORPAY_KEY_ID,
                "supported_methods": SUPPORTED_METHODS,
            }
        if has_stripe:
            return {
                "gateway": "stripe_test",
                "is_live_gateway": True,
                "is_simulated": False,
                "label": "Stripe Test Mode",
                "stripe_publishable_key": Config.STRIPE_PUBLISHABLE_KEY,
                "supported_methods": SUPPORTED_METHODS,
            }

    return {
        "gateway": "simulated_demo",
        "is_live_gateway": False,
        "is_simulated": True,
        "label": "Simulated Demonstration Payment Mode (No real gateway credentials configured)",
        "supported_methods": SUPPORTED_METHODS,
    }


def create_payment_order(booking_doc: dict, payment_method: str) -> tuple[dict, str]:
    """Create a payment order with configured test gateway or simulated mode."""
    if payment_method not in SUPPORTED_METHODS:
        return {}, f"Unsupported payment method. Choose from: {', '.join(SUPPORTED_METHODS)}"

    status = get_gateway_status()
    amount_inr = float(booking_doc["total_amount"])
    amount_paise = int(round(amount_inr * 100))

    if status["gateway"] == "razorpay_test":
        import razorpay

        client = razorpay.Client(auth=(Config.RAZORPAY_KEY_ID, Config.RAZORPAY_KEY_SECRET))
        order = client.order.create(
            {
                "amount": amount_paise,
                "currency": "INR",
                "receipt": booking_doc["booking_id"],
                "payment_capture": 1,
            }
        )
        return {
            "gateway": "razorpay_test",
            "order_id": order["id"],
            "amount": amount_inr,
            "amount_paise": amount_paise,
            "currency": "INR",
            "razorpay_key_id": Config.RAZORPAY_KEY_ID,
            "payment_method": payment_method,
            "is_simulated": False,
        }, ""

    if status["gateway"] == "stripe_test":
        import stripe

        stripe.api_key = Config.STRIPE_SECRET_KEY
        intent = stripe.PaymentIntent.create(
            amount=amount_paise,
            currency="inr",
            metadata={"booking_id": booking_doc["booking_id"], "method": payment_method},
        )
        return {
            "gateway": "stripe_test",
            "order_id": intent["id"],
            "client_secret": intent["client_secret"],
            "amount": amount_inr,
            "currency": "INR",
            "stripe_publishable_key": Config.STRIPE_PUBLISHABLE_KEY,
            "payment_method": payment_method,
            "is_simulated": False,
        }, ""

    # Clearly identified simulated demonstration order
    demo_order_id = f"DEMO-ORD-{secrets.token_hex(4).upper()}"
    return {
        "gateway": "simulated_demo",
        "order_id": demo_order_id,
        "amount": amount_inr,
        "currency": "INR",
        "payment_method": payment_method,
        "is_simulated": True,
        "notice": (
            "Simulated Demonstration Payment Mode active because live/test gateway API keys "
            "are not configured. No real money is charged or verified."
        ),
    }, ""


def verify_and_record_payment(db, booking_doc: dict, passenger_id: str, payload: dict):
    """
    Verify payment outcome (via Razorpay signature / Stripe intent / explicit simulated demo mode)
    and update bookings + payments collections.
    """
    payment_method = (payload.get("payment_method") or "").strip()
    if payment_method not in SUPPORTED_METHODS:
        return None, "Invalid payment method.", 400

    status = get_gateway_status()
    gateway = payload.get("gateway") or status["gateway"]
    simulate_outcome = (payload.get("simulate_outcome") or "success").lower()
    now_iso = datetime.now(timezone.utc).isoformat()
    txn_id = f"TXN-{secrets.token_hex(5).upper()}"

    if gateway == "razorpay_test":
        if not (Config.RAZORPAY_KEY_ID and Config.RAZORPAY_KEY_SECRET):
            return None, "Razorpay credentials are not configured.", 400
        rp_order_id = payload.get("razorpay_order_id", "")
        rp_payment_id = payload.get("razorpay_payment_id", "")
        rp_signature = payload.get("razorpay_signature", "")
        if not (rp_order_id and rp_payment_id and rp_signature):
            return None, "Missing Razorpay verification parameters.", 400
        digest = hmac.new(
            Config.RAZORPAY_KEY_SECRET.encode("utf-8"),
            f"{rp_order_id}|{rp_payment_id}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(digest, rp_signature):
            return None, "Razorpay payment signature verification failed.", 400
        txn_id = rp_payment_id
        payment_status = "Verified (Test Gateway)"
        booking_status = "Confirmed"
        is_verified = True

    elif gateway == "stripe_test":
        if not Config.STRIPE_SECRET_KEY:
            return None, "Stripe credentials are not configured.", 400
        intent_id = payload.get("payment_intent_id", "")
        if not intent_id:
            return None, "Missing Stripe payment_intent_id.", 400
        import stripe

        stripe.api_key = Config.STRIPE_SECRET_KEY
        intent = stripe.PaymentIntent.retrieve(intent_id)
        if intent.get("status") != "succeeded":
            return None, f"Stripe PaymentIntent not succeeded (status: {intent.get('status')}).", 400
        txn_id = intent_id
        payment_status = "Verified (Test Gateway)"
        booking_status = "Confirmed"
        is_verified = True

    else:
        # Simulated Demonstration Mode - explicitly labelled, never claims real gateway verification
        gateway = "simulated_demo"
        if simulate_outcome == "fail":
            payment_doc = {
                "transaction_id": txn_id,
                "order_id": payload.get("order_id") or f"DEMO-ORD-{secrets.token_hex(4).upper()}",
                "booking_id": booking_doc["booking_id"],
                "passenger_id": passenger_id,
                "service_type": booking_doc["service_type"],
                "amount": float(booking_doc["total_amount"]),
                "currency": "INR",
                "payment_method": payment_method,
                "payment_details_masked": _mask_payment_input(payment_method, payload),
                "gateway_mode": "simulated_demo",
                "is_gateway_verified": False,
                "status": "Failed",
                "created_at": now_iso,
            }
            res = db.payments.insert_one(payment_doc)
            payment_doc["_id"] = res.inserted_id
            db.bookings.update_one(
                {"booking_id": booking_doc["booking_id"]},
                {
                    "$set": {
                        "payment_status": "Failed",
                        "booking_status": "Payment Failed",
                        "payment_id": txn_id,
                        "payment_method": payment_method,
                        "gateway_mode": "simulated_demo",
                        "updated_at": now_iso,
                    }
                },
            )
            return payment_doc, "Simulated payment failed as requested.", 402

        payment_status = "Simulated Paid (Demo Mode)"
        booking_status = "Confirmed"
        is_verified = False

    payment_doc = {
        "transaction_id": txn_id,
        "order_id": payload.get("order_id") or f"ORD-{secrets.token_hex(4).upper()}",
        "booking_id": booking_doc["booking_id"],
        "passenger_id": passenger_id,
        "service_type": booking_doc["service_type"],
        "amount": float(booking_doc["total_amount"]),
        "currency": "INR",
        "payment_method": payment_method,
        "payment_details_masked": _mask_payment_input(payment_method, payload),
        "gateway_mode": gateway,
        "is_gateway_verified": is_verified,
        "status": payment_status,
        "created_at": now_iso,
    }
    res = db.payments.insert_one(payment_doc)
    payment_doc["_id"] = res.inserted_id

    db.bookings.update_one(
        {"booking_id": booking_doc["booking_id"]},
        {
            "$set": {
                "payment_status": payment_status,
                "booking_status": booking_status,
                "payment_id": txn_id,
                "payment_method": payment_method,
                "gateway_mode": gateway,
                "updated_at": now_iso,
            }
        },
    )

    return payment_doc, None, 200


def _mask_payment_input(method: str, payload: dict) -> str:
    """Never store raw card/UPI credentials; store only safe masked summary."""
    if method in ("Debit Card", "Credit Card"):
        card = "".join(ch for ch in str(payload.get("card_number", "")) if ch.isdigit())
        last4 = card[-4:] if len(card) >= 4 else "XXXX"
        return f"Card ending in {last4}"
    if method in ("UPI", "Google Pay", "PhonePe"):
        upi = str(payload.get("upi_id") or "demo@upi").strip()
        if "@" in upi:
            user, domain = upi.split("@", 1)
            masked_user = (user[:2] + "***") if len(user) > 2 else "***"
            return f"{masked_user}@{domain}"
        return "UPI Demo Handle"
    if method == "Net Banking":
        bank = str(payload.get("bank_name") or "Demo Bank").strip()[:40]
        return f"NetBanking - {bank}"
    return method
