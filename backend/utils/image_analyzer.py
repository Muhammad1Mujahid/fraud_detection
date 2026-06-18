"""
Image Analysis Module
Detects tampering, compression artifacts, and visual anomalies
Uses OpenCV and PIL for image forensics
"""

import logging
import hashlib
import math
from typing import Optional
import numpy as np

logger = logging.getLogger(__name__)

try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False

try:
    from PIL import Image
    import imagehash
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

try:
    import qrcode
    from pyzbar import pyzbar
    QR_AVAILABLE = True
except ImportError:
    QR_AVAILABLE = False


def compute_image_hash(image_path: str) -> str:
    """Compute SHA256 hash of raw image bytes for exact duplicate detection"""
    try:
        with open(image_path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except Exception as e:
        logger.error("Hash computation error: %s", e)
        return ""


def compute_perceptual_hash(image_path: str) -> str:
    """
    Compute perceptual hash (pHash) for near-duplicate detection
    Similar images will have similar hashes even with minor edits
    """
    if not PIL_AVAILABLE:
        return ""
    try:
        img = Image.open(image_path)
        phash = imagehash.phash(img)
        return str(phash)
    except Exception as e:
        logger.error("pHash error: %s", e)
        return ""


def analyze_image_tampering(image_path: str) -> dict:
    """
    Comprehensive image tampering analysis
    Returns tampering signals and confidence scores
    """
    results = {
        "ela_score": 0,           # Error Level Analysis score
        "noise_inconsistency": 0,  # Noise level inconsistency
        "compression_artifacts": 0,
        "edge_anomaly": 0,
        "metadata_flags": [],
        "suspicious_regions": 0,
        "overall_tamper_score": 0  # 0-100
    }

    if not CV2_AVAILABLE or not PIL_AVAILABLE:
        logger.warning("CV2/PIL not available, skipping tamper analysis")
        return results

    try:
        # --- Error Level Analysis (ELA) ---
        ela_score = _error_level_analysis(image_path)
        results["ela_score"] = ela_score

        # --- Load image for further analysis ---
        img = cv2.imread(image_path)
        if img is None:
            return results

        # --- Noise Inconsistency Detection ---
        noise_score = _detect_noise_inconsistency(img)
        results["noise_inconsistency"] = noise_score

        # --- Compression Artifact Analysis ---
        artifact_score = _detect_compression_artifacts(img)
        results["compression_artifacts"] = artifact_score

        # --- Edge Anomaly Detection ---
        edge_score = _detect_edge_anomalies(img)
        results["edge_anomaly"] = edge_score

        # --- Metadata Analysis ---
        meta_flags = _analyze_metadata(image_path)
        results["metadata_flags"] = meta_flags

        # --- Combined Tamper Score ---
        # Weighted combination of signals
        tamper_score = (
            ela_score * 0.35 +
            noise_score * 0.25 +
            artifact_score * 0.20 +
            edge_score * 0.20
        )
        results["overall_tamper_score"] = min(100, round(tamper_score))

    except Exception as e:
        logger.error("Tamper analysis error: %s", e)

    return results


def _error_level_analysis(image_path: str, quality: int = 90) -> float:
    """
    ELA detects if parts of image were saved at different quality levels
    Tampered regions often show different error levels
    Returns 0-100 score (higher = more suspicious)
    """
    try:
        import io
        img = Image.open(image_path).convert("RGB")

        # Save at known quality
        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=quality)
        buffer.seek(0)
        recompressed = Image.open(buffer).convert("RGB")

        # Compute ELA
        orig_arr = np.array(img, dtype=np.float32)
        recomp_arr = np.array(recompressed, dtype=np.float32)

        diff = np.abs(orig_arr - recomp_arr)
        ela_mean = np.mean(diff)

        # Normalize to 0-100 (typical range 0-50)
        score = min(100, ela_mean * 2)

        # High variance in ELA suggests localized editing
        ela_std = np.std(diff)
        if ela_std > 20:
            score = min(100, score + 20)

        return round(float(score), 2)

    except Exception as e:
        logger.debug("ELA error: %s", e)
        return 0.0


def _detect_noise_inconsistency(img) -> float:
    """
    Detect if different regions have inconsistent noise patterns
    Tampered regions often have different noise characteristics
    Returns 0-100 score
    """
    try:
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        # Divide into grid and compute local noise
        h, w = gray.shape
        grid_size = 4
        cell_h, cell_w = h // grid_size, w // grid_size

        noise_levels = []
        for i in range(grid_size):
            for j in range(grid_size):
                cell = gray[
                    i*cell_h:(i+1)*cell_h,
                    j*cell_w:(j+1)*cell_w
                ]
                if cell.size > 0:
                    # Laplacian variance as noise measure
                    lap = cv2.Laplacian(cell, cv2.CV_64F)
                    noise_levels.append(np.var(lap))

        if len(noise_levels) < 2:
            return 0.0

        noise_arr = np.array(noise_levels)
        mean_noise = np.mean(noise_arr)
        std_noise = np.std(noise_arr)

        # High coefficient of variation indicates inconsistency
        if mean_noise == 0:
            return 0.0

        cv_score = (std_noise / mean_noise) * 100
        return min(100, round(cv_score, 2))

    except Exception as e:
        logger.debug("Noise analysis error: %s", e)
        return 0.0


def _detect_compression_artifacts(img) -> float:
    """
    Detect JPEG blocking artifacts - common in screenshots of edited images
    Returns 0-100 score
    """
    try:
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
        h, w = gray.shape

        # JPEG blocks are 8x8 - check discontinuities at block boundaries
        block_score = 0.0
        count = 0

        for i in range(8, h - 8, 8):
            for j in range(8, w - 8, 8):
                # Vertical boundary
                left_col = gray[i-4:i+4, j-1]
                right_col = gray[i-4:i+4, j]
                block_score += abs(np.mean(left_col) - np.mean(right_col))
                count += 1

        avg_score = block_score / count if count > 0 else 0
        return min(100, round(avg_score * 0.5, 2))

    except Exception as e:
        logger.debug("Compression artifact error: %s", e)
        return 0.0


def _detect_edge_anomalies(img) -> float:
    """
    Detect unnatural sharp edges that may indicate copy-paste operations
    Returns 0-100 score
    """
    try:
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        # Canny edges
        edges = cv2.Canny(gray, 50, 150)

        # Sharp localized edge density is suspicious
        h, w = edges.shape
        grid = 8
        cell_h, cell_w = h // grid, w // grid

        densities = []
        for i in range(grid):
            for j in range(grid):
                cell = edges[i*cell_h:(i+1)*cell_h, j*cell_w:(j+1)*cell_w]
                density = np.sum(cell > 0) / cell.size
                densities.append(density)

        densities = np.array(densities)
        # High variance in edge density indicates anomalies
        if np.mean(densities) == 0:
            return 0.0

        cv = np.std(densities) / np.mean(densities)
        return min(100, round(cv * 60, 2))

    except Exception as e:
        logger.debug("Edge anomaly error: %s", e)
        return 0.0


def _analyze_metadata(image_path: str) -> list:
    """Check image metadata for suspicious flags"""
    flags = []
    try:
        img = Image.open(image_path)
        exif = img._getexif() if hasattr(img, "_getexif") else None

        if exif is None:
            flags.append("No EXIF metadata (possible screenshot)")

        # Check image mode
        if img.mode not in ["RGB", "RGBA"]:
            flags.append(f"Unusual color mode: {img.mode}")

        # Check dimensions ratio (screenshots have specific ratios)
        w, h = img.size
        ratio = w / h if h > 0 else 1
        if ratio < 0.3 or ratio > 3.0:
            flags.append("Unusual aspect ratio")

    except Exception as e:
        logger.debug("Metadata analysis error: %s", e)

    return flags


def extract_qr_code(image_path: str) -> Optional[str]:
    """Extract QR code data from image if present"""
    if not CV2_AVAILABLE:
        return None
    try:
        img = cv2.imread(image_path)
        if img is None:
            return None

        detector = cv2.QRCodeDetector()
        data, vertices, _ = detector.detectAndDecode(img)
        if data:
            return data
        return None
    except Exception as e:
        logger.debug("QR extraction error: %s", e)
        return None


def get_image_dimensions(image_path: str) -> dict:
    """Get image dimensions and format info"""
    try:
        img = Image.open(image_path)
        return {
            "width": img.width,
            "height": img.height,
            "format": img.format,
            "mode": img.mode
        }
    except Exception:
        return {"width": 0, "height": 0, "format": "unknown", "mode": "unknown"}
