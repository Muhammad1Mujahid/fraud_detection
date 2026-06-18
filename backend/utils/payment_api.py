"""
Payment API Verification Module
Simulates verification with Easypaisa, JazzCash, and bank APIs
In production: replace with real API calls
"""

import logging
import random
import re
from datetime import datetime, timedelta
from typing import Optional

logger = logging.getLogger(__name__)

# Simulated transaction database (in production: real API)
MOCK_TRANSACTIONS = {
    "EP-2024-001234": {
        "amount": 500.0, "status": "Success",
        "timestamp": datetime.now() - timedelta(seconds=45),
        "sender": "Hamid Khan", "receiver": "Hassan Store"
    },
    "JC-2024-789012": {
        "amount": 1500.0, "status": "Success",
        "timestamp": datetime.now() - timedelta(seconds=90),
        "sender": "Ayesha Malik", "receiver": "Al-Noor Pharmacy"
    },
    "TXN-2024-556677": {
        "amount": 250.0, "status": "Success",
        "timestamp": datetime.now() - timedelta(seconds=30),
        "sender": "Bilal Ahmed", "receiver": "Karachi Bakers"
    },
    "HBL-TXN-998877": {
        "amount": 5000.0, "status": "Success",
        "timestamp": datetime.now() - timedelta(minutes=3),
        "sender": "Tariq Mehmood", "receiver": "Super Mart"
    },
    "FAKE-0000-0000": {
        "amount": 999.0, "status": "Failed",
        "timestamp": datetime.now() - timedelta(days=7),
        "sender": "Test User", "receiver": "Nobody"
    }
}


def verify_transaction(
    transaction_id: Optional[str],
    amount: Optional[float],
    sender: Optional[str],
    receiver: Optional[str],
    payment_app: Optional[str] = None
) -> dict:
    """
    Verify transaction against payment API
    Simulates: Easypaisa, JazzCash, HBL mobile APIs
    
    Returns:
        dict with verified, match_details, discrepancies
    """
    result = {
        "api_available": True,
        "verified": False,
        "match_score": 0,
        "discrepancies": [],
        "api_response": None,
        "simulated": True  # Flag that this is simulated
    }

    if not transaction_id:
        result["api_available"] = False
        result["discrepancies"].append("No transaction ID to verify")
        return result

    # Normalize transaction ID
    txn_id_clean = transaction_id.strip().upper()

    # Check mock database
    db_record = None
    for key, value in MOCK_TRANSACTIONS.items():
        if key.upper() == txn_id_clean or key.upper() in txn_id_clean:
            db_record = value
            break

    # Simulate API availability (95% uptime)
    if random.random() < 0.05:
        result["api_available"] = False
        result["discrepancies"].append("Payment API temporarily unavailable")
        return result

    if db_record is None:
        # Transaction not found - could be legitimate (just not in mock DB)
        # In production: API call would confirm this
        result["api_response"] = "Transaction not found in payment system"
        result["verified"] = False
        result["match_score"] = 20  # Low confidence, not necessarily fraud

        # For transactions with valid-looking IDs, give benefit of doubt
        if _looks_like_valid_id(transaction_id):
            result["match_score"] = 40
            result["discrepancies"].append("Transaction ID format valid but unverifiable")
        else:
            result["discrepancies"].append("Transaction ID format unrecognized")

        return result

    # Transaction found - verify details
    result["api_response"] = "Transaction found in payment system"
    match_score = 50  # Base score for finding the transaction

    # Verify status
    if db_record["status"] != "Success":
        result["discrepancies"].append(f"Transaction status: {db_record['status']} (not Success)")
        match_score -= 30

    # Verify amount (within 1% tolerance)
    if amount is not None:
        api_amount = db_record["amount"]
        if abs(amount - api_amount) / max(api_amount, 1) < 0.01:
            match_score += 25
        else:
            result["discrepancies"].append(
                f"Amount mismatch: screenshot shows {amount:.2f}, API shows {api_amount:.2f}"
            )
            match_score -= 20

    # Verify timestamp proximity
    api_ts = db_record["timestamp"]
    now = datetime.now()
    age_seconds = (now - api_ts).total_seconds()

    if age_seconds <= 180:  # Within 3 minutes
        match_score += 25
    elif age_seconds <= 600:  # Within 10 minutes
        match_score += 10
    else:
        result["discrepancies"].append(
            f"Transaction is {int(age_seconds/60)} minutes old according to API"
        )
        match_score -= 15

    result["match_score"] = max(0, min(100, match_score))
    result["verified"] = match_score >= 75
    result["api_data"] = {
        "status": db_record["status"],
        "api_amount": db_record["amount"],
        "api_timestamp": db_record["timestamp"].strftime("%Y-%m-%d %H:%M:%S")
    }

    return result


def _looks_like_valid_id(txn_id: str) -> bool:
    """Check if transaction ID follows known formats"""
    patterns = [
        r'^EP[-\s]?\d{6,15}$',           # Easypaisa
        r'^JC[-\s]?\d{6,15}$',           # JazzCash
        r'^[A-Z]{2,4}[-]\d{4}[-]\d{6,}', # Generic: XX-YYYY-NNNNNN
        r'^\d{10,18}$',                   # Pure numeric
        r'^TXN[-\s]?\d{6,15}$',           # Generic TXN
        r'^REF[-\s]?\d{6,15}$',           # Reference number
    ]
    for p in patterns:
        if re.match(p, txn_id.strip().upper()):
            return True
    return False
