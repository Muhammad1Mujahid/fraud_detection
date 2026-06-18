"""
OCR Extraction Module
Uses Tesseract to extract transaction data from payment screenshots
"""

import re
import logging
from datetime import datetime
from typing import Optional

logger = logging.getLogger(__name__)

try:
    import pytesseract
    from PIL import Image
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False
    logger.warning("pytesseract not available")

try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False


def preprocess_image(image_path: str):
    try:
        if CV2_AVAILABLE:
            import cv2, numpy as np
            img = cv2.imread(image_path)
            if img is None:
                from PIL import Image as PILImage
                return PILImage.open(image_path)
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            thresh = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                           cv2.THRESH_BINARY, 11, 2)
            denoised = cv2.fastNlMeansDenoising(thresh, h=10)
            from PIL import Image as PILImage
            return PILImage.fromarray(denoised)
        else:
            from PIL import Image as PILImage
            return PILImage.open(image_path)
    except Exception as e:
        logger.error("Preprocess error: %s", e)
        try:
            from PIL import Image as PILImage
            return PILImage.open(image_path)
        except Exception:
            return None


def extract_text_from_image(image_path: str) -> dict:
    if not OCR_AVAILABLE:
        return _mock_ocr()
    try:
        img = preprocess_image(image_path)
        if img is None:
            return {"text": "", "confidence": 0, "words": []}

        ocr_data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT,
                                              config="--psm 6 --oem 3")
        confidences = [c for c, t in zip(ocr_data["conf"], ocr_data["text"])
                       if c > 0 and str(t).strip()]
        avg_conf = sum(confidences) / len(confidences) if confidences else 0

        raw_text = pytesseract.image_to_string(img, config="--psm 6 --oem 3")
        words = [{"word": t, "conf": c}
                 for t, c in zip(ocr_data["text"], ocr_data["conf"])
                 if str(t).strip() and c > 0]

        return {"text": raw_text, "confidence": round(avg_conf / 100, 3), "words": words}
    except Exception as e:
        logger.error("OCR error: %s", e)
        return {"text": "", "confidence": 0, "words": []}


def _mock_ocr() -> dict:
    text = """JazzCash Payment Receipt
Transaction ID: TXN-2024-JC-789012
Amount: PKR 1,500.00
From: Ali Hassan
To: Khan General Store
Date: 2024-01-15 Time: 14:32:05
Status: Successful"""
    return {"text": text, "confidence": 0.85, "words": []}


def parse_transaction_data(ocr_text: str) -> dict:
    text_lower = ocr_text.lower()
    lines = [l.strip() for l in ocr_text.split('\n') if l.strip()]

    result = {
        "transaction_id": None, "amount": None, "sender": None,
        "receiver": None, "timestamp": None, "status": None,
        "payment_app": None, "raw_text": ocr_text
    }

    # --- Payment App ---
    if "jazzcash" in text_lower or "jazz cash" in text_lower:
        result["payment_app"] = "JazzCash"
    elif "easypaisa" in text_lower or "easy paisa" in text_lower:
        result["payment_app"] = "Easypaisa"
    elif "hbl" in text_lower:
        result["payment_app"] = "HBL"
    elif "meezan" in text_lower:
        result["payment_app"] = "Meezan Bank"
    elif "ubl" in text_lower:
        result["payment_app"] = "UBL"
    elif "nayapay" in text_lower or "naya pay" in text_lower:
        result["payment_app"] = "NayaPay"
    else:
        result["payment_app"] = "Unknown"

    # --- Transaction ID: line-aware extraction ---
    # Strategy 1: find "Transaction ID/1D" label → next line is the ID
    for i, line in enumerate(lines):
        if re.search(r'transaction\s*[il1]?d', line, re.IGNORECASE):
            if i + 1 < len(lines):
                cand = lines[i + 1].strip()
                if re.match(r'^[A-Z0-9][A-Z0-9\-]{3,24}$', cand, re.IGNORECASE):
                    result["transaction_id"] = cand
                    break
            # Also try inline: "Transaction ID: XXX"
            m = re.search(r'transaction\s*[il1]?d[:\s#]+([A-Z0-9\-]{4,25})', line, re.IGNORECASE)
            if m:
                result["transaction_id"] = m.group(1).strip()
                break

    # Strategy 2: reference number patterns
    if not result["transaction_id"]:
        patterns = [
            r'(?:ref(?:erence)?\s*(?:no\.?|#|:)|txn\s*(?:id|#|:)|trn[:\s])([A-Z0-9\-]{4,25})',
            r'\b((?:JC|EP|HBL|TXN|REF|TRN)[\-\s]?\d{4}[\-\s]?\d{4,})\b',
            r'\b(\d{10,18})\b',
        ]
        for p in patterns:
            m = re.search(p, ocr_text, re.IGNORECASE)
            if m:
                candidate = m.group(1).strip()
                # Reject common false positives
                if candidate.lower() not in ('erence', 'ref', 'no', 'id'):
                    result["transaction_id"] = candidate
                    break

    # --- Amount ---
    amount_patterns = [
        r'pkr\s*([0-9,]+(?:\.[0-9]{1,2})?)',
        r'rs\.?\s*([0-9,]+(?:\.[0-9]{1,2})?)',
        r'amount[:\s]+([0-9,]+(?:\.[0-9]{1,2})?)',
        r'\b([0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]{2})?)\b',
        r'\b([0-9]+\.[0-9]{2})\b',
    ]
    for p in amount_patterns:
        m = re.search(p, text_lower)
        if m:
            try:
                result["amount"] = float(m.group(1).replace(",", ""))
                break
            except ValueError:
                continue

    # --- Timestamp ---
    ts_patterns = [
        r'(\d{4}[-/]\d{2}[-/]\d{2})[T\s]+(\d{2}:\d{2}(?::\d{2})?)',
        r'(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})[T\s]+(\d{2}:\d{2}(?::\d{2})?)',
        r'(\d{1,2}\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{4})',
        r'(\d{2}:\d{2}:\d{2})',
    ]
    for p in ts_patterns:
        m = re.search(p, ocr_text, re.IGNORECASE)
        if m:
            groups = m.groups()
            result["timestamp"] = f"{groups[0]} {groups[1]}" if len(groups) >= 2 else groups[0]
            break

    # --- Sender (line after "From") ---
    for i, line in enumerate(lines):
        if re.match(r'^from$', line, re.IGNORECASE) and i + 1 < len(lines):
            cand = lines[i + 1].strip()
            if re.match(r'^[A-Za-z][A-Za-z\s]{2,30}$', cand):
                result["sender"] = cand.title()
                break
    if not result["sender"]:
        m = re.search(r'(?:from|sender|paid by|debit)[:\s]+([A-Za-z][A-Za-z\s]{2,30})',
                      ocr_text, re.IGNORECASE)
        if m:
            result["sender"] = m.group(1).strip().title()

    # --- Receiver (line after "To") ---
    for i, line in enumerate(lines):
        if re.match(r'^to$', line, re.IGNORECASE) and i + 1 < len(lines):
            cand = lines[i + 1].strip()
            if re.match(r'^[A-Za-z][A-Za-z\s\-]{2,35}$', cand):
                result["receiver"] = cand.title()
                break
    if not result["receiver"]:
        m = re.search(r'(?:to|receiver|recipient|paid to|credit|beneficiary)[:\s]+([A-Za-z][A-Za-z\s\-]{2,35})',
                      ocr_text, re.IGNORECASE)
        if m:
            result["receiver"] = m.group(1).strip().title()

    # --- Status ---
    if re.search(r'\b(success(?:ful)?|completed?|approved|confirmed)\b', text_lower):
        result["status"] = "Success"
    elif re.search(r'\b(fail(?:ed)?|declined?|rejected|error)\b', text_lower):
        result["status"] = "Failed"
    elif re.search(r'\b(pending|processing|in\s*progress)\b', text_lower):
        result["status"] = "Pending"
    else:
        result["status"] = "Unknown"

    return result


def parse_timestamp(ts_string: str) -> Optional[datetime]:
    if not ts_string:
        return None
    formats = [
        "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M",
        "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M",
        "%d-%m-%Y %H:%M:%S", "%d-%m-%Y %H:%M",
        "%Y/%m/%d %H:%M:%S", "%Y/%m/%d %H:%M",
        "%d %b %Y", "%B %d, %Y", "%H:%M:%S",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(ts_string.strip(), fmt)
        except ValueError:
            continue
    return None
