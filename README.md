# 🛡️ Fraud Detection— AI-Powered Payment Fraud Detection

> **Stop fake transaction screenshots before they cost you money.**  
> An end-to-end fraud detection system built for the Pakistan payment ecosystem (Easypaisa, JazzCash, HBL, Meezan, UBL).

---

## 🎯 What It Does

Merchants (shopkeepers, cafes, pharmacies) can upload a customer's payment screenshot and instantly know if it's:
- ✅ **Genuine** — Fresh, verified, first-time transaction
- ⚠️ **Suspicious** — Delayed, unverifiable, or anomalous
- 🚨 **Fraudulent** — Fake, tampered, or reused screenshot (replay attack)

---

## 🏗️ Architecture

```
payshield/
├── backend/               # Python Flask API
│   ├── app.py             # Entry point
│   ├── routes/
│   │   ├── verify.py      # POST /api/verify
│   │   └── admin.py       # GET /api/admin/stats, /api/admin/logs
│   ├── models/
│   │   └── fraud_model.py # LR + KNN + KMeans ensemble
│   ├── utils/
│   │   ├── ocr_extractor.py   # Tesseract OCR pipeline
│   │   ├── image_analyzer.py  # ELA, tampering, hashing
│   │   └── payment_api.py     # Simulated API verification
│   ├── database/
│   │   └── db.py          # SQLite operations
│   └── requirements.txt
├── frontend/
│   └── index.html         # Complete single-file web app
├── sample_screenshots/
│   ├── generate_samples.py
│   └── sample_screenshots/   # 7 test images
└── README.md
```

---

## ⚡ Quick Start

### Prerequisites
- Python 3.10+
- Tesseract OCR installed

### 1. Install Tesseract

**Ubuntu/Debian:**
```bash
sudo apt-get install tesseract-ocr
```

**macOS:**
```bash
brew install tesseract
```

**Windows:**
Download from: https://github.com/UB-Mannheim/tesseract/wiki

### 2. Install Python Dependencies
```bash
cd backend
pip install -r requirements.txt
```

### 3. Start the Backend
```bash
cd backend
python app.py
# API running at http://localhost:5000
```

### 4. Open the Frontend
Open `frontend/index.html` in your browser directly (no server needed).

Or serve it:
```bash
cd frontend
python -m http.server 8080
# Open http://localhost:8080
```

### 5. Generate Test Screenshots
```bash
cd sample_screenshots
python generate_samples.py
```

---

## 🤖 AI Models Used

### Ensemble Architecture
The system uses **3 ML models trained on synthetic fraud patterns**:

| Model | Role | Weight |
|-------|------|--------|
| **Logistic Regression** | Linear fraud probability boundary | 40% |
| **KNN (K=5)** | Nearest-neighbor pattern matching | 40% |
| **KMeans (k=3)** | Anomaly detection via cluster distance | 20% |

### Features (10-dimensional vector)
```python
[
  ocr_confidence,       # 0-1: How readable is the text?
  time_delta_ratio,     # 0-1: How old is the transaction?
  is_duplicate,         # 0/1: Seen before?
  tamper_score,         # 0-100: Image manipulation?
  ela_score,            # 0-100: Error Level Analysis
  noise_score,          # 0-100: Noise inconsistency
  has_transaction_id,   # 0/1: ID present?
  has_amount,           # 0/1: Amount present?
  has_timestamp,        # 0/1: Timestamp present?
  api_verified,         # 0/1: API confirmed?
]
```

### Training Data
- **150 genuine** samples: High OCR confidence, fresh, verified
- **100 suspicious** samples: Medium confidence, delayed, unverified  
- **100 fraudulent** samples: Low confidence, old, duplicates, tampered

---

## 🔍 Detection Methods

### 1. OCR Text Extraction (Tesseract)
- Extracts: transaction ID, amount, sender, receiver, timestamp, status
- Supports: Easypaisa, JazzCash, HBL, Meezan, UBL, NayaPay formats
- Confidence scoring per word

### 2. Timestamp Validation
| Status | Condition |
|--------|-----------|
| ✅ Valid | Transaction < 2 minutes old |
| ⚠️ Delayed | 2–10 minutes old |
| 🔴 High Risk | > 10 minutes old |
| 🔴 Future | Timestamp in future |

### 3. Replay Attack Detection
- **SHA256 hash**: Exact duplicate image detection
- **Perceptual hash (pHash)**: Near-duplicate (edited screenshots)
- **Transaction ID**: Same TXN ID used twice

### 4. Image Forensics
- **Error Level Analysis (ELA)**: Detects JPEG re-compression from editing
- **Noise Inconsistency**: Different image regions with different noise
- **Compression Artifacts**: Block boundary analysis
- **Edge Anomalies**: Unnatural sharp edges from copy-paste

### 5. Payment API Verification
Simulated (replace with real APIs in production):
- Checks transaction ID exists
- Verifies amount matches
- Confirms timestamp proximity

---

## 📡 API Reference

### POST `/api/verify`
Upload screenshot for analysis.

**Request:** `multipart/form-data`
```
image: <file> (PNG, JPG, JPEG, WEBP, max 10MB)
```

**Response:**
```json
{
  "session_id": "abc123",
  "verdict": "Genuine | Suspicious | Fraudulent",
  "fraud_score": 0,
  "time_status": "Valid | Delayed | HighRisk | Unknown",
  "confidence": 0.92,
  "flags": ["NO_TIMESTAMP", "API_UNVERIFIED"],
  "reasoning": ["✓ Fresh transaction (45s ago)", "✓ Good OCR confidence"],
  "extracted_data": {
    "transaction_id": "JC-2024-789012",
    "amount": 1500.0,
    "amount_formatted": "PKR 1,500.00",
    "sender": "Ayesha Malik",
    "receiver": "Al-Noor Pharmacy",
    "timestamp": "2024-01-15 14:32:05",
    "status": "Success",
    "payment_app": "JazzCash"
  },
  "analysis_details": {
    "ocr_confidence": 0.85,
    "time_delta_seconds": 45,
    "tamper_score": 12,
    "is_duplicate_by_id": false,
    "is_duplicate_by_hash": false
  },
  "api_verification": {
    "verified": true,
    "match_score": 90,
    "discrepancies": []
  },
  "ml_details": {
    "model": "LR+KNN+KMeans Ensemble",
    "lr_probabilities": {"genuine": 0.95, "suspicious": 0.04, "fraudulent": 0.01},
    "knn_probabilities": {"genuine": 0.92, "suspicious": 0.06, "fraudulent": 0.02}
  }
}
```

### GET `/api/admin/stats`
```json
{
  "total": 42,
  "genuine": 30,
  "suspicious": 8,
  "fraudulent": 4,
  "duplicates": 3,
  "avg_fraud_score": 22.5
}
```

### GET `/api/admin/logs`
Returns last 100 verification records.

### GET `/api/health`
System health check with dependency status.

---

## 🧪 Test Scenarios

| File | Scenario | Expected |
|------|----------|----------|
| `01_jazzcash_genuine_fresh.png` | Fresh JazzCash | ✅ Genuine |
| `02_easypaisa_genuine.png` | Fresh Easypaisa | ✅ Genuine |
| `03_jazzcash_delayed.png` | 10 min old | ⚠️ Suspicious |
| `04_easypaisa_failed.png` | Failed status | 🚨 Fraudulent |
| `05_hbl_bank_transfer.png` | HBL transfer | ✅ Genuine |
| `06_old_screenshot_high_risk.png` | 1 hour old | 🚨 Fraudulent |
| `07_no_txn_id.png` | No transaction ID | ⚠️ Suspicious |

**Replay Attack Test:**
1. Upload `01_jazzcash_genuine_fresh.png` → Genuine
2. Upload same file again → Fraudulent (DUPLICATE flagged)

---

## 🔧 Production Integration

### Connect Real Payment APIs
Edit `backend/utils/payment_api.py`:

```python
# Replace mock with real API call
async def verify_jazzcash(txn_id, amount):
    response = await httpx.post(
        "https://sandbox.jazzcash.com.pk/api/v1/verify",
        headers={"Authorization": f"Bearer {JAZZCASH_API_KEY}"},
        json={"transaction_id": txn_id, "amount": amount}
    )
    return response.json()
```

### Environment Variables
```bash
JAZZCASH_API_KEY=your_key_here
EASYPAISA_API_KEY=your_key_here
FLASK_SECRET_KEY=strong_random_key
```

---

## 🔐 Security Notes
- Images are deleted after processing (only hash stored)
- No sensitive data logged beyond transaction IDs
- Rate limiting ready to implement per IP
- CORS configured for controlled access

---

## 📊 Fraud Score Guide

| Score | Verdict | Action |
|-------|---------|--------|
| 0–34 | 🟢 Genuine | Accept payment |
| 35–64 | 🟡 Suspicious | Ask customer to show live transfer |
| 65–100 | 🔴 Fraudulent | Reject — confirm via phone banking |
