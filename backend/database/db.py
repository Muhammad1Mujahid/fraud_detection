"""
Database layer using SQLite
Stores transaction records and verification logs
"""

import sqlite3
import os
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "payshield.db")


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Initialize database tables"""
    conn = get_connection()
    cursor = conn.cursor()

    # Transaction records - stores seen transactions to detect replays
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            transaction_id TEXT,
            amount REAL,
            sender TEXT,
            receiver TEXT,
            timestamp TEXT,
            image_hash TEXT,
            phash TEXT,
            first_seen DATETIME DEFAULT CURRENT_TIMESTAMP,
            seen_count INTEGER DEFAULT 1
        )
    """)

    # Verification logs - every verification attempt
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS verification_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT,
            image_filename TEXT,
            transaction_id TEXT,
            extracted_amount TEXT,
            extracted_timestamp TEXT,
            fraud_score INTEGER,
            verdict TEXT,
            time_delta_seconds INTEGER,
            is_duplicate BOOLEAN,
            ocr_confidence REAL,
            api_verified BOOLEAN,
            flags TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # IP rate limiting
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS rate_limits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ip_address TEXT,
            request_count INTEGER DEFAULT 1,
            window_start DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()
    logger.info("Database initialized at: %s", DB_PATH)


def find_transaction(transaction_id: str, image_hash: str, phash: str):
    """Check if transaction has been seen before (replay detection)"""
    conn = get_connection()
    cursor = conn.cursor()

    result = {"by_id": None, "by_hash": None, "by_phash": None}

    # Check by transaction ID
    if transaction_id:
        row = cursor.execute(
            "SELECT * FROM transactions WHERE transaction_id = ?",
            (transaction_id,)
        ).fetchone()
        if row:
            result["by_id"] = dict(row)

    # Check by exact image hash
    if image_hash:
        row = cursor.execute(
            "SELECT * FROM transactions WHERE image_hash = ?",
            (image_hash,)
        ).fetchone()
        if row:
            result["by_hash"] = dict(row)

    # Check by perceptual hash (similar images)
    if phash:
        rows = cursor.execute(
            "SELECT * FROM transactions WHERE phash IS NOT NULL"
        ).fetchall()
        for r in rows:
            if r["phash"] and _hamming_distance(phash, r["phash"]) <= 8:
                result["by_phash"] = dict(r)
                break

    conn.close()
    return result


def _hamming_distance(hash1: str, hash2: str) -> int:
    """Calculate hamming distance between two hex hashes"""
    try:
        n1 = int(hash1, 16)
        n2 = int(hash2, 16)
        xor = n1 ^ n2
        return bin(xor).count('1')
    except Exception:
        return 999


def save_transaction(transaction_id, amount, sender, receiver, timestamp_str, image_hash, phash):
    """Save new transaction or increment seen count"""
    conn = get_connection()
    cursor = conn.cursor()

    existing = cursor.execute(
        "SELECT id, seen_count FROM transactions WHERE transaction_id = ? OR image_hash = ?",
        (transaction_id, image_hash)
    ).fetchone()

    if existing:
        cursor.execute(
            "UPDATE transactions SET seen_count = seen_count + 1 WHERE id = ?",
            (existing["id"],)
        )
    else:
        cursor.execute("""
            INSERT INTO transactions 
            (transaction_id, amount, sender, receiver, timestamp, image_hash, phash)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (transaction_id, amount, sender, receiver, timestamp_str, image_hash, phash))

    conn.commit()
    conn.close()


def log_verification(session_id, image_filename, transaction_id, extracted_amount,
                     extracted_timestamp, fraud_score, verdict, time_delta_seconds,
                     is_duplicate, ocr_confidence, api_verified, flags):
    """Log every verification attempt"""
    conn = get_connection()
    cursor = conn.cursor()

    import json
    flags_str = json.dumps(flags) if isinstance(flags, list) else str(flags)

    cursor.execute("""
        INSERT INTO verification_logs 
        (session_id, image_filename, transaction_id, extracted_amount,
         extracted_timestamp, fraud_score, verdict, time_delta_seconds,
         is_duplicate, ocr_confidence, api_verified, flags)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (session_id, image_filename, transaction_id, extracted_amount,
          extracted_timestamp, fraud_score, verdict, time_delta_seconds,
          is_duplicate, ocr_confidence, api_verified, flags_str))

    conn.commit()
    conn.close()


def get_all_logs(limit=100):
    """Get recent verification logs for admin dashboard"""
    conn = get_connection()
    cursor = conn.cursor()
    rows = cursor.execute(
        "SELECT * FROM verification_logs ORDER BY created_at DESC LIMIT ?",
        (limit,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_stats():
    """Get summary statistics"""
    conn = get_connection()
    cursor = conn.cursor()

    total = cursor.execute("SELECT COUNT(*) as c FROM verification_logs").fetchone()["c"]
    genuine = cursor.execute(
        "SELECT COUNT(*) as c FROM verification_logs WHERE verdict='Genuine'"
    ).fetchone()["c"]
    suspicious = cursor.execute(
        "SELECT COUNT(*) as c FROM verification_logs WHERE verdict='Suspicious'"
    ).fetchone()["c"]
    fraudulent = cursor.execute(
        "SELECT COUNT(*) as c FROM verification_logs WHERE verdict='Fraudulent'"
    ).fetchone()["c"]
    duplicates = cursor.execute(
        "SELECT COUNT(*) as c FROM verification_logs WHERE is_duplicate=1"
    ).fetchone()["c"]
    avg_score = cursor.execute(
        "SELECT AVG(fraud_score) as a FROM verification_logs"
    ).fetchone()["a"] or 0

    conn.close()
    return {
        "total": total,
        "genuine": genuine,
        "suspicious": suspicious,
        "fraudulent": fraudulent,
        "duplicates": duplicates,
        "avg_fraud_score": round(avg_score, 1)
    }
