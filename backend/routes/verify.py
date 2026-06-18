"""
Verification API Routes
Main endpoint for screenshot verification
"""

import os
import uuid
import logging
from datetime import datetime
from flask import Blueprint, request, jsonify, current_app

from utils.ocr_extractor import extract_text_from_image, parse_transaction_data, parse_timestamp
from utils.image_analyzer import (
    compute_image_hash, compute_perceptual_hash,
    analyze_image_tampering, extract_qr_code, get_image_dimensions
)
from utils.payment_api import verify_transaction
from models.fraud_model import get_model
from database.db import find_transaction, save_transaction, log_verification

logger = logging.getLogger(__name__)
verify_bp = Blueprint("verify", __name__)

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "bmp", "webp"}


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


@verify_bp.route("/verify", methods=["POST"])
def verify_screenshot():
    """
    Main endpoint: accepts payment screenshot, returns fraud analysis
    
    Input: multipart/form-data with 'image' file
    Output: JSON with fraud score, verdict, extracted data
    """
    session_id = str(uuid.uuid4())[:8]

    # --- Validate input ---
    if "image" not in request.files:
        return jsonify({"error": "No image provided", "code": "NO_IMAGE"}), 400

    file = request.files["image"]
    if not file.filename or not allowed_file(file.filename):
        return jsonify({
            "error": "Invalid file type. Accepted: PNG, JPG, JPEG, GIF, BMP, WEBP",
            "code": "INVALID_FILE"
        }), 400

    # --- Save uploaded file ---
    ext = file.filename.rsplit(".", 1)[1].lower()
    safe_filename = f"{session_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}.{ext}"
    upload_path = os.path.join(current_app.config["UPLOAD_FOLDER"], safe_filename)
    file.save(upload_path)
    logger.info("[%s] Processing: %s", session_id, safe_filename)

    try:
        result = _process_screenshot(session_id, upload_path, safe_filename)
        return jsonify(result), 200

    except Exception as e:
        logger.error("[%s] Processing error: %s", session_id, str(e), exc_info=True)
        return jsonify({"error": "Internal processing error", "code": "PROCESSING_ERROR"}), 500

    finally:
        # Clean up uploaded file (store only hash, not image)
        try:
            if os.path.exists(upload_path):
                os.remove(upload_path)
        except Exception:
            pass


def _process_screenshot(session_id: str, image_path: str, filename: str) -> dict:
    """Core processing pipeline"""
    now = datetime.now()
    flags = []

    # ==== STEP 1: Image Hashing ====
    img_hash = compute_image_hash(image_path)
    phash = compute_perceptual_hash(image_path)
    img_dims = get_image_dimensions(image_path)

    # ==== STEP 2: Duplicate/Replay Detection ====
    duplicate_check = find_transaction(None, img_hash, phash)
    is_duplicate_by_hash = duplicate_check["by_hash"] is not None
    is_duplicate_by_phash = duplicate_check["by_phash"] is not None

    if is_duplicate_by_hash:
        flags.append("EXACT_DUPLICATE_IMAGE")
    if is_duplicate_by_phash:
        flags.append("SIMILAR_IMAGE_DETECTED")

    # ==== STEP 3: OCR Extraction ====
    ocr_result = extract_text_from_image(image_path)
    ocr_text = ocr_result.get("text", "")
    ocr_confidence = ocr_result.get("confidence", 0)

    parsed = parse_transaction_data(ocr_text)
    transaction_id = parsed.get("transaction_id")
    amount = parsed.get("amount")
    sender = parsed.get("sender")
    receiver = parsed.get("receiver")
    timestamp_str = parsed.get("timestamp")
    status = parsed.get("status")
    payment_app = parsed.get("payment_app")

    # ==== STEP 4: Transaction ID Duplicate Check ====
    if transaction_id:
        txn_duplicate = find_transaction(transaction_id, None, None)
        is_duplicate_by_id = txn_duplicate["by_id"] is not None
        if is_duplicate_by_id:
            flags.append("DUPLICATE_TRANSACTION_ID")
    else:
        is_duplicate_by_id = False
        flags.append("NO_TRANSACTION_ID")

    # ==== STEP 5: Timestamp Validation ====
    parsed_ts = parse_timestamp(timestamp_str) if timestamp_str else None
    time_delta_seconds = None
    time_status = "Unknown"

    if parsed_ts:
        delta = now - parsed_ts
        time_delta_seconds = int(delta.total_seconds())

        if time_delta_seconds < 0:
            time_status = "FutureTimestamp"
            flags.append("FUTURE_TIMESTAMP")
        elif time_delta_seconds <= 120:
            time_status = "Valid"
        elif time_delta_seconds <= 600:
            time_status = "Delayed"
            flags.append("DELAYED_TRANSACTION")
        else:
            time_status = "HighRisk"
            flags.append("OLD_TRANSACTION")
    else:
        flags.append("NO_TIMESTAMP")

    # ==== STEP 6: Image Tampering Analysis ====
    tamper_analysis = analyze_image_tampering(image_path)
    tamper_score = tamper_analysis.get("overall_tamper_score", 0)
    if tamper_score > 60:
        flags.append("IMAGE_TAMPERING_DETECTED")

    # ==== STEP 7: QR Code Extraction ====
    qr_data = extract_qr_code(image_path)

    # ==== STEP 8: Payment API Verification ====
    api_result = verify_transaction(
        transaction_id, amount, sender, receiver, payment_app
    )
    api_verified = api_result.get("verified", False)
    if not api_verified:
        flags.append("API_UNVERIFIED")

    # ==== STEP 9: Transaction Status Check ====
    if status == "Failed":
        flags.append("FAILED_TRANSACTION_STATUS")

    # ==== STEP 10: ML Fraud Scoring ====
    signals = {
        "ocr_confidence": ocr_confidence,
        "time_delta_seconds": time_delta_seconds,
        "is_duplicate": is_duplicate_by_id or is_duplicate_by_hash or is_duplicate_by_phash,
        "is_duplicate_by_id": is_duplicate_by_id,
        "is_duplicate_by_hash": is_duplicate_by_hash,
        "is_duplicate_by_phash": is_duplicate_by_phash,
        "tamper_score": tamper_score,
        "ela_score": tamper_analysis.get("ela_score", 0),
        "noise_score": tamper_analysis.get("noise_inconsistency", 0),
        "has_transaction_id": bool(transaction_id),
        "has_amount": bool(amount),
        "has_timestamp": bool(timestamp_str),
        "api_verified": api_verified,
        "transaction_status": status,
    }

    model = get_model()
    prediction = model.predict(signals)

    fraud_score = prediction["fraud_score"]
    verdict = prediction["verdict"]
    reasoning = prediction.get("reasoning", [])

    # ==== STEP 11: Save to Database ====
    save_transaction(
        transaction_id, amount, sender, receiver,
        timestamp_str, img_hash, phash
    )
    log_verification(
        session_id, filename, transaction_id, str(amount),
        timestamp_str, fraud_score, verdict, time_delta_seconds,
        bool(is_duplicate_by_id or is_duplicate_by_hash),
        ocr_confidence, api_verified, flags
    )

    # ==== STEP 12: Build Response ====
    return {
        "session_id": session_id,
        "verdict": verdict,
        "fraud_score": fraud_score,
        "time_status": time_status,
        "confidence": prediction.get("confidence", 0),
        "flags": flags,
        "reasoning": reasoning,
        "extracted_data": {
            "transaction_id": transaction_id,
            "amount": amount,
            "amount_formatted": f"PKR {amount:,.2f}" if amount else None,
            "sender": sender,
            "receiver": receiver,
            "timestamp": timestamp_str,
            "status": status,
            "payment_app": payment_app,
        },
        "analysis_details": {
            "ocr_confidence": round(ocr_confidence, 3),
            "time_delta_seconds": time_delta_seconds,
            "time_status": time_status,
            "is_duplicate_by_id": is_duplicate_by_id,
            "is_duplicate_by_hash": is_duplicate_by_hash,
            "is_duplicate_by_phash": is_duplicate_by_phash,
            "tamper_score": tamper_score,
            "ela_score": tamper_analysis.get("ela_score", 0),
            "image_dimensions": img_dims,
        },
        "api_verification": {
            "verified": api_verified,
            "api_available": api_result.get("api_available", False),
            "match_score": api_result.get("match_score", 0),
            "discrepancies": api_result.get("discrepancies", []),
            "simulated": api_result.get("simulated", True),
        },
        "qr_code": qr_data,
        "ml_details": {
            "model": prediction.get("model", "Unknown"),
            "lr_probabilities": prediction.get("lr_probabilities"),
            "knn_probabilities": prediction.get("knn_probabilities"),
            "anomaly_score": prediction.get("anomaly_score"),
        },
        "processed_at": now.isoformat(),
    }
