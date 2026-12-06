# TaskHub — Courier Logistics, Document Archive & Payment Gateway Platform

**Live Logistics & Subscription Demo:** [https://taskhub.pythonanywhere.com/logistics](https://taskhub.pythonanywhere.com/logistics)

TaskHub is a full-stack Django 5.2 SaaS and operations platform built for courier dispatch management, subscription-gated monthly document archives, automated payment gateway verification (PayMongo API & live webhooks + QR/SMS auto-matching), and e-commerce storefront operations.

---

## Live Demo & Payment Gateway Walkthrough

1. **Open the Logistics Portal:** Go to [https://taskhub.pythonanywhere.com/logistics](https://taskhub.pythonanywhere.com/logistics)
2. **Sign in with the Demo Account:**
   * **Username:** `demo`
   * **Password:** `demo1234`
3. **Test Live Subscription Unlock (PayMongo Test Mode):**
   * Attempt a protected action inside the **Courier & Logistics Hub** (or click the unlock prompt to open `/archive/subscribe/courier-archive/`).
   * Select any paid subscription tier and choose **PayMongo**.
   * Complete the **PayMongo Test Mode** checkout (GCash, Maya, or Card test authorization).
   * PayMongo sends a live webhook event to `/archive/subscribe/webhook/paymongo/`, verifying the signature and automatically unlocking access—then redirecting straight back to `/logistics`.
   * *(Note: Demo account access automatically expires after **5 minutes** so anyone can re-test the checkout and webhook flow from scratch.)*

---

## Core Payment & SaaS Features

* **PayMongo Checkout & Signature-Verified Webhooks (`archive`):**
  * Creates dynamic PayMongo Checkout Sessions for tiered subscription plans (`trial`, `timed_pass`, `monthly`, `permanent`).
  * Listens for live `checkout_session.payment.paid` webhook events, verifies the HMAC signature, records the payment reference, and activates access in real time.
* **Bidirectional QR & SMS Payment Auto-Unlock:**
  * Supports manual QR wallet transfers paired with an incoming MacroDroid SMS webhook endpoint that automatically matches transactions by exact amount and reference number.
* **Single-Row Subscription & Access Control:**
  * Enforces access across routes and POST actions via a custom `@require_product` decorator and `UserProductAccess` model (`unique_together` per user and service slug) with seamless `?next=` redirect recovery.
* **Courier & Logistics Hub (`logistics`):**
  * Group-scoped dispatch management, recipient directory with Philippine mobile/landline validation, automated daily dispatch codes, and print-ready waybill/PDF generation.
* **Cloud-Backed Monthly Document Archive (`archive`):**
  * Categorized monthly document uploads (`Receiving Copy`, `JRS Waybill`) stored securely on **Cloudflare R2** object storage (`django-storages` + `boto3`).
* **Online Storefront (`store`):**
  * Product catalog, category filtering, shopping cart, and order management.

---

## Tech Stack

* **Backend:** Python 3.13, Django 5.2
* **Payments & Webhooks:** PayMongo Checkout API & Webhooks, Custom QR + MacroDroid SMS Webhook
* **Cloud Storage:** Cloudflare R2 (S3-compatible object storage), WhiteNoise
* **Frontend:** HTML5, CSS3, Bootstrap 5, Vanilla JavaScript
* **Deployment:** PythonAnywhere

---

## Local Setup

1. **Clone the repository:**
   ```bash
   git clone https://github.com
   cd taskhub
   ```

2. **Create and activate a virtual environment:**
   ```bash
   python -m venv venv
   source venv/bin/activate  # Windows Git Bash: source venv/Scripts/activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables:**
   Create a `.env` file in the project root:
   ```env
   SECRET_KEY=your-django-secret-key
   DEBUG=True
   PAYMONGO_SECRET_KEY=sk_test_...
   PAYMONGO_WEBHOOK_SECRET=whsk_...
   R2_ACCESS_KEY_ID=your-r2-access-key
   R2_SECRET_ACCESS_KEY=your-r2-secret-key
   R2_BUCKET_NAME=your-bucket-name
   R2_ENDPOINT_URL=https://<account-id>.r2.cloudflarestorage.com
   ```

5. **Run migrations and start the development server:**
   ```bash
   python manage.py migrate
   python manage.py runserver
   ```