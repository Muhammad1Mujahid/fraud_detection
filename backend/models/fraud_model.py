"""
AI Fraud Detection Model
Uses Logistic Regression + KNN ensemble for fraud classification
Features are engineered from OCR, image analysis, and temporal signals
"""

import logging
import numpy as np
from datetime import datetime
from typing import Optional

logger = logging.getLogger(__name__)

try:
    from sklearn.linear_model import LogisticRegression
    from sklearn.neighbors import KNeighborsClassifier
    from sklearn.preprocessing import StandardScaler
    from sklearn.cluster import KMeans
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False
    logger.warning("scikit-learn not available, using rule-based scoring")


class FraudDetectionModel:
    """
    Ensemble fraud detection using:
    1. Logistic Regression - linear fraud probability
    2. KNN - similarity to known fraud patterns
    3. KMeans - anomaly detection via cluster distance
    4. Rule-based signals as features
    """

    def __init__(self):
        self.scaler = None
        self.lr_model = None
        self.knn_model = None
        self.kmeans_model = None
        self.is_trained = False

        if SKLEARN_AVAILABLE:
            self._initialize_models()
            self._train_with_synthetic_data()

    def _initialize_models(self):
        """Initialize ML models"""
        self.scaler = StandardScaler()
        self.lr_model = LogisticRegression(
            C=1.0,
            max_iter=500,
            class_weight="balanced",
            random_state=42
        )
        self.knn_model = KNeighborsClassifier(
            n_neighbors=5,
            metric="euclidean",
            weights="distance"
        )
        self.kmeans_model = KMeans(
            n_clusters=3,  # Genuine, Suspicious, Fraudulent
            random_state=42,
            n_init=10
        )

    def _generate_synthetic_training_data(self):
        """
        Generate synthetic labeled training data for initial model training
        Features: [ocr_confidence, time_delta_ratio, is_duplicate, 
                   tamper_score, ela_score, noise_score, has_txn_id,
                   has_amount, has_timestamp, api_verified]
        Labels: 0=Genuine, 1=Suspicious, 2=Fraudulent
        """
        np.random.seed(42)
        samples = []
        labels = []

        # --- Genuine transactions (class 0) ---
        # High OCR confidence, low time delta, not duplicate, low tamper score
        for _ in range(150):
            samples.append([
                np.random.uniform(0.75, 1.0),    # ocr_confidence
                np.random.uniform(0.0, 0.3),      # time_delta_ratio (0=fresh, 1=old)
                0,                                 # is_duplicate
                np.random.uniform(0, 20),          # tamper_score
                np.random.uniform(0, 15),          # ela_score
                np.random.uniform(0, 25),          # noise_score
                1,                                 # has_txn_id
                1,                                 # has_amount
                1,                                 # has_timestamp
                1,                                 # api_verified
            ])
            labels.append(0)

        # --- Suspicious transactions (class 1) ---
        # Medium confidence, delayed, possibly duplicate-ish
        for _ in range(100):
            samples.append([
                np.random.uniform(0.4, 0.75),     # ocr_confidence
                np.random.uniform(0.3, 0.7),       # time_delta_ratio
                np.random.choice([0, 1], p=[0.7, 0.3]),  # is_duplicate
                np.random.uniform(20, 60),          # tamper_score
                np.random.uniform(15, 45),          # ela_score
                np.random.uniform(25, 65),          # noise_score
                np.random.choice([0, 1], p=[0.3, 0.7]),  # has_txn_id
                1,                                  # has_amount
                np.random.choice([0, 1], p=[0.2, 0.8]),  # has_timestamp
                0,                                  # api_verified
            ])
            labels.append(1)

        # --- Fraudulent transactions (class 2) ---
        # Low confidence, old/missing timestamp, duplicate, high tamper
        for _ in range(100):
            samples.append([
                np.random.uniform(0.1, 0.5),       # ocr_confidence
                np.random.uniform(0.7, 1.0),        # time_delta_ratio
                np.random.choice([0, 1], p=[0.2, 0.8]),  # is_duplicate
                np.random.uniform(60, 100),          # tamper_score
                np.random.uniform(40, 100),          # ela_score
                np.random.uniform(60, 100),          # noise_score
                np.random.choice([0, 1], p=[0.6, 0.4]),  # has_txn_id
                np.random.choice([0, 1], p=[0.3, 0.7]),  # has_amount
                np.random.choice([0, 1], p=[0.5, 0.5]),  # has_timestamp
                0,                                   # api_verified
            ])
            labels.append(2)

        return np.array(samples), np.array(labels)

    def _train_with_synthetic_data(self):
        """Train models on synthetic data for initial deployment"""
        try:
            X, y = self._generate_synthetic_training_data()

            # Scale features
            X_scaled = self.scaler.fit_transform(X)

            # Train Logistic Regression
            self.lr_model.fit(X_scaled, y)

            # Train KNN
            self.knn_model.fit(X_scaled, y)

            # Train KMeans for anomaly detection
            self.kmeans_model.fit(X_scaled)

            self.is_trained = True
            logger.info("ML models trained on %d synthetic samples", len(X))

        except Exception as e:
            logger.error("Model training error: %s", e)
            self.is_trained = False

    def extract_features(self, signals: dict) -> np.ndarray:
        """
        Extract feature vector from analysis signals
        
        Args:
            signals: dict with keys from various analyzers
        Returns:
            numpy array of features
        """
        # Time delta ratio (0=just now, 1=very old)
        time_delta = signals.get("time_delta_seconds", 0)
        if time_delta is None:
            time_delta_ratio = 0.5  # Unknown
        elif time_delta < 0:
            time_delta_ratio = 0.4  # Future timestamp - suspicious
        else:
            # Map 0-3600 seconds to 0-1
            time_delta_ratio = min(1.0, time_delta / 3600)

        features = [
            signals.get("ocr_confidence", 0),
            time_delta_ratio,
            1 if signals.get("is_duplicate", False) else 0,
            signals.get("tamper_score", 0),
            signals.get("ela_score", 0),
            signals.get("noise_score", 0),
            1 if signals.get("has_transaction_id", False) else 0,
            1 if signals.get("has_amount", False) else 0,
            1 if signals.get("has_timestamp", False) else 0,
            1 if signals.get("api_verified", False) else 0,
        ]

        return np.array(features).reshape(1, -1)

    def predict(self, signals: dict) -> dict:
        """
        Run fraud prediction on extracted signals
        
        Returns:
            dict with fraud_score (0-100), verdict, confidence, reasoning
        """
        features = self.extract_features(signals)
        reasoning = []

        if self.is_trained and SKLEARN_AVAILABLE:
            return self._ml_predict(features, signals, reasoning)
        else:
            return self._rule_based_predict(signals, reasoning)

    def _ml_predict(self, features, signals, reasoning) -> dict:
        """ML-based prediction using ensemble"""
        try:
            features_scaled = self.scaler.transform(features)

            # --- Logistic Regression prediction ---
            lr_proba = self.lr_model.predict_proba(features_scaled)[0]
            lr_class = np.argmax(lr_proba)

            # --- KNN prediction ---
            knn_proba = self.knn_model.predict_proba(features_scaled)[0]
            knn_class = np.argmax(knn_proba)

            # --- KMeans anomaly score ---
            distances = self.kmeans_model.transform(features_scaled)[0]
            min_distance = np.min(distances)
            anomaly_score = min(100, min_distance * 20)

            # --- Ensemble combination (weighted average) ---
            # Weight: LR=40%, KNN=40%, KMeans anomaly=20%
            fraud_proba_lr = lr_proba[1] * 0.5 + lr_proba[2] * 1.0
            fraud_proba_knn = knn_proba[1] * 0.5 + knn_proba[2] * 1.0
            fraud_proba_combined = (
                fraud_proba_lr * 0.4 +
                fraud_proba_knn * 0.4 +
                (anomaly_score / 100) * 0.2
            )

            # Convert to 0-100 fraud score
            base_score = min(100, fraud_proba_combined * 100)

            # Add rule-based boosters
            rule_score, rule_reasoning = self._compute_rule_score(signals)
            reasoning.extend(rule_reasoning)

            # Final score = 70% ML + 30% rules
            fraud_score = int(base_score * 0.7 + rule_score * 0.3)
            fraud_score = max(0, min(100, fraud_score))

            # Determine verdict
            verdict, verdict_reasoning = self._get_verdict(fraud_score, signals)
            reasoning.extend(verdict_reasoning)

            # Confidence from ML agreement
            ml_agree = lr_class == knn_class
            confidence = round(
                max(lr_proba) * 0.5 + max(knn_proba) * 0.5 +
                (0.1 if ml_agree else -0.1), 3
            )

            return {
                "fraud_score": fraud_score,
                "verdict": verdict,
                "confidence": min(1.0, max(0.0, confidence)),
                "ml_class": int(lr_class),
                "lr_probabilities": {
                    "genuine": round(float(lr_proba[0]), 3),
                    "suspicious": round(float(lr_proba[1]), 3),
                    "fraudulent": round(float(lr_proba[2]), 3)
                },
                "knn_probabilities": {
                    "genuine": round(float(knn_proba[0]), 3),
                    "suspicious": round(float(knn_proba[1]), 3),
                    "fraudulent": round(float(knn_proba[2]), 3)
                },
                "anomaly_score": round(float(anomaly_score), 2),
                "reasoning": reasoning,
                "model": "LR+KNN+KMeans Ensemble"
            }

        except Exception as e:
            logger.error("ML prediction error: %s", e)
            return self._rule_based_predict(signals, reasoning)

    def _compute_rule_score(self, signals: dict) -> tuple:
        """Rule-based scoring as supplementary signal"""
        score = 0
        reasoning = []

        # Duplicate detection (strongest signal)
        if signals.get("is_duplicate_by_id"):
            score += 90
            reasoning.append("⚠️ DUPLICATE: Same transaction ID seen before")
        elif signals.get("is_duplicate_by_hash"):
            score += 95
            reasoning.append("⚠️ DUPLICATE: Identical screenshot reused")
        elif signals.get("is_duplicate_by_phash"):
            score += 70
            reasoning.append("⚠️ SIMILAR: Near-duplicate screenshot detected")

        # Timestamp freshness
        time_delta = signals.get("time_delta_seconds", 0)
        if time_delta is None:
            score += 30
            reasoning.append("⚠️ No timestamp found in screenshot")
        elif time_delta > 300:  # 5 minutes
            score += 60
            reasoning.append(f"⚠️ DELAYED: Screenshot is {time_delta}s old")
        elif time_delta > 120:  # 2 minutes
            score += 35
            reasoning.append(f"⚠️ DELAYED: Screenshot is {time_delta//60}m{time_delta%60}s old")
        elif time_delta < 0:
            score += 50
            reasoning.append("⚠️ Future timestamp detected")
        else:
            reasoning.append(f"✓ Fresh transaction ({time_delta}s ago)")

        # OCR confidence
        ocr_conf = signals.get("ocr_confidence", 0)
        if ocr_conf < 0.3:
            score += 30
            reasoning.append(f"⚠️ Low OCR confidence ({ocr_conf:.0%})")
        elif ocr_conf > 0.7:
            reasoning.append(f"✓ Good OCR confidence ({ocr_conf:.0%})")

        # Missing critical fields
        if not signals.get("has_transaction_id"):
            score += 20
            reasoning.append("⚠️ No transaction ID found")
        if not signals.get("has_amount"):
            score += 25
            reasoning.append("⚠️ No amount found")

        # Image tampering
        tamper = signals.get("tamper_score", 0)
        if tamper > 70:
            score += 40
            reasoning.append(f"⚠️ High image tampering score ({tamper:.0f}/100)")
        elif tamper > 40:
            score += 20
            reasoning.append(f"⚠️ Moderate tampering indicators ({tamper:.0f}/100)")

        # API verification
        if signals.get("api_verified") is True:
            score = max(0, score - 30)
            reasoning.append("✓ Transaction verified via payment API")
        elif signals.get("api_verified") is False:
            score += 20
            reasoning.append("⚠️ Transaction could not be API-verified")

        # Failed transaction status
        if signals.get("transaction_status") == "Failed":
            score += 60
            reasoning.append("⚠️ CRITICAL: Transaction shows FAILED status")

        return min(100, score), reasoning

    def _rule_based_predict(self, signals: dict, reasoning: list) -> dict:
        """Pure rule-based fallback when ML unavailable"""
        rule_score, rule_reasoning = self._compute_rule_score(signals)
        reasoning.extend(rule_reasoning)
        verdict, verdict_reasoning = self._get_verdict(rule_score, signals)
        reasoning.extend(verdict_reasoning)

        return {
            "fraud_score": rule_score,
            "verdict": verdict,
            "confidence": 0.75,
            "reasoning": reasoning,
            "model": "Rule-Based Engine"
        }

    def _get_verdict(self, fraud_score: int, signals: dict) -> tuple:
        """Map fraud score to verdict"""
        reasoning = []

        # Hard override: duplicate = always fraud
        if signals.get("is_duplicate_by_id") or signals.get("is_duplicate_by_hash"):
            return "Fraudulent", ["🔴 REPLAY ATTACK: This transaction was already processed"]

        if fraud_score >= 65:
            return "Fraudulent", [f"🔴 High risk score ({fraud_score}/100)"]
        elif fraud_score >= 35:
            return "Suspicious", [f"🟡 Medium risk score ({fraud_score}/100)"]
        else:
            return "Genuine", [f"🟢 Low risk score ({fraud_score}/100)"]


# Singleton instance
_model_instance = None


def get_model() -> FraudDetectionModel:
    global _model_instance
    if _model_instance is None:
        _model_instance = FraudDetectionModel()
    return _model_instance
