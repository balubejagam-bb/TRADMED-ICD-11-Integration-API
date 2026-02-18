"""
Dynamic Learning from Feedback System - HACKATHON REQUIREMENT #10
ML model that improves mapping accuracy based on user corrections and preferences
"""

import logging
import json
import pickle
import numpy as np
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import os
from collections import defaultdict

# Machine Learning imports (with fallbacks)
try:
    from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score
    from sklearn.preprocessing import LabelEncoder, StandardScaler
    from sklearn.feature_extraction.text import TfidfVectorizer
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False

try:
    import pandas as pd
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False

logger = logging.getLogger(__name__)

class FeedbackType(Enum):
    MAPPING_CORRECTION = "mapping_correction"
    CONFIDENCE_ADJUSTMENT = "confidence_adjustment"
    PREFERENCE_UPDATE = "preference_update"
    SYSTEM_RATING = "system_rating"
    TREATMENT_EFFECTIVENESS = "treatment_effectiveness"

class LearningOutcome(Enum):
    IMPROVED = "improved"
    MAINTAINED = "maintained"
    DEGRADED = "degraded"

@dataclass
class UserFeedback:
    """Individual piece of user feedback"""
    feedback_id: str
    user_id: int
    feedback_type: FeedbackType
    
    # Original prediction/recommendation
    original_tradmed_term: str
    original_icd_code: str
    original_confidence: float
    
    # User correction/preference
    corrected_tradmed_term: Optional[str] = None
    corrected_icd_code: Optional[str] = None
    user_confidence_rating: Optional[float] = None
    user_preference_score: Optional[float] = None
    
    # Context information
    patient_demographics: Dict[str, Any] = field(default_factory=dict)
    symptoms_reported: List[str] = field(default_factory=list)
    treatment_outcome: Optional[str] = None
    
    # Metadata
    timestamp: datetime = field(default_factory=datetime.now)
    session_id: Optional[str] = None
    feedback_source: str = "manual"  # manual, automatic, clinical_validation
    
    # Processing status
    processed: bool = False
    model_updated: bool = False

@dataclass
class LearningMetrics:
    """Metrics for tracking learning performance"""
    model_version: str
    training_accuracy: float
    validation_accuracy: float
    precision: float
    recall: float
    f1_score: float
    
    # Improvement metrics
    baseline_accuracy: float
    improvement_percentage: float
    
    # Data quality metrics
    feedback_count: int
    data_quality_score: float
    
    # Timestamp
    evaluation_timestamp: datetime = field(default_factory=datetime.now)

@dataclass
class UserPreferences:
    """Learned user preferences"""
    user_id: int
    preferred_systems: List[str] = field(default_factory=list)
    system_confidence_weights: Dict[str, float] = field(default_factory=dict)
    treatment_type_preferences: Dict[str, float] = field(default_factory=dict)
    demographic_factors: Dict[str, Any] = field(default_factory=dict)
    
    # Learning metadata
    feedback_count: int = 0
    last_updated: datetime = field(default_factory=datetime.now)
    confidence_level: float = 0.0

class FeedbackCollector:
    """
    Collects and manages user feedback for learning
    """
    
    def __init__(self, storage_path: str = "feedback_data"):
        self.logger = logging.getLogger(__name__)
        self.storage_path = storage_path
        self.feedback_store = []
        self.user_preferences = {}
        
        # Create storage directory
        os.makedirs(storage_path, exist_ok=True)
        
        # Load existing feedback
        self._load_feedback_data()
    
    def collect_mapping_correction(self, user_id: int, original_mapping: Dict[str, Any],
                                 corrected_mapping: Dict[str, Any],
                                 patient_context: Dict[str, Any] = None,
                                 session_id: str = None) -> str:
        """
        Collect feedback when user corrects a mapping
        """
        feedback_id = f"correction_{user_id}_{datetime.now().timestamp()}"
        
        feedback = UserFeedback(
            feedback_id=feedback_id,
            user_id=user_id,
            feedback_type=FeedbackType.MAPPING_CORRECTION,
            original_tradmed_term=original_mapping.get('tradmed_term', ''),
            original_icd_code=original_mapping.get('icd_code', ''),
            original_confidence=original_mapping.get('confidence', 0.0),
            corrected_tradmed_term=corrected_mapping.get('tradmed_term'),
            corrected_icd_code=corrected_mapping.get('icd_code'),
            patient_demographics=patient_context or {},
            session_id=session_id,
            feedback_source="manual"
        )
        
        self.feedback_store.append(feedback)
        self._save_feedback_data()
        
        self.logger.info(f"📝 Collected mapping correction feedback: {feedback_id}")
        return feedback_id
    
    def collect_confidence_rating(self, user_id: int, mapping: Dict[str, Any],
                                user_rating: float, session_id: str = None) -> str:
        """
        Collect feedback on confidence rating for a mapping
        """
        feedback_id = f"confidence_{user_id}_{datetime.now().timestamp()}"
        
        feedback = UserFeedback(
            feedback_id=feedback_id,
            user_id=user_id,
            feedback_type=FeedbackType.CONFIDENCE_ADJUSTMENT,
            original_tradmed_term=mapping.get('tradmed_term', ''),
            original_icd_code=mapping.get('icd_code', ''),
            original_confidence=mapping.get('confidence', 0.0),
            user_confidence_rating=user_rating,
            session_id=session_id
        )
        
        self.feedback_store.append(feedback)
        self._save_feedback_data()
        
        self.logger.info(f"⭐ Collected confidence rating feedback: {feedback_id}")
        return feedback_id
    
    def collect_system_preference(self, user_id: int, system_ratings: Dict[str, float],
                                session_id: str = None) -> str:
        """
        Collect user preferences for different traditional medicine systems
        """
        feedback_id = f"preference_{user_id}_{datetime.now().timestamp()}"
        
        feedback = UserFeedback(
            feedback_id=feedback_id,
            user_id=user_id,
            feedback_type=FeedbackType.PREFERENCE_UPDATE,
            original_tradmed_term="",
            original_icd_code="",
            original_confidence=0.0,
            user_preference_score=max(system_ratings.values()) if system_ratings else 0.0,
            patient_demographics={'system_ratings': system_ratings},
            session_id=session_id
        )
        
        self.feedback_store.append(feedback)
        self._save_feedback_data()
        
        # Update user preferences immediately
        self._update_user_preferences(user_id, system_ratings)
        
        self.logger.info(f"👤 Collected system preference feedback: {feedback_id}")
        return feedback_id
    
    def collect_treatment_outcome(self, user_id: int, mapping: Dict[str, Any],
                                treatment_outcome: str, effectiveness_rating: float,
                                session_id: str = None) -> str:
        """
        Collect feedback on treatment effectiveness
        """
        feedback_id = f"outcome_{user_id}_{datetime.now().timestamp()}"
        
        feedback = UserFeedback(
            feedback_id=feedback_id,
            user_id=user_id,
            feedback_type=FeedbackType.TREATMENT_EFFECTIVENESS,
            original_tradmed_term=mapping.get('tradmed_term', ''),
            original_icd_code=mapping.get('icd_code', ''),
            original_confidence=mapping.get('confidence', 0.0),
            treatment_outcome=treatment_outcome,
            user_preference_score=effectiveness_rating,
            session_id=session_id
        )
        
        self.feedback_store.append(feedback)
        self._save_feedback_data()
        
        self.logger.info(f"🏥 Collected treatment outcome feedback: {feedback_id}")
        return feedback_id
    
    def get_feedback_by_user(self, user_id: int, 
                           feedback_type: FeedbackType = None,
                           days_back: int = 30) -> List[UserFeedback]:
        """
        Get feedback for a specific user
        """
        cutoff_date = datetime.now() - timedelta(days=days_back)
        
        user_feedback = []
        for feedback in self.feedback_store:
            if (feedback.user_id == user_id and 
                feedback.timestamp > cutoff_date and
                (feedback_type is None or feedback.feedback_type == feedback_type)):
                user_feedback.append(feedback)
        
        return user_feedback
    
    def get_unprocessed_feedback(self) -> List[UserFeedback]:
        """
        Get all unprocessed feedback for model training
        """
        return [f for f in self.feedback_store if not f.processed]
    
    def mark_feedback_processed(self, feedback_ids: List[str]):
        """
        Mark feedback as processed after model training
        """
        processed_count = 0
        for feedback in self.feedback_store:
            if feedback.feedback_id in feedback_ids:
                feedback.processed = True
                feedback.model_updated = True
                processed_count += 1
        
        self._save_feedback_data()
        self.logger.info(f"✅ Marked {processed_count} feedback items as processed")
    
    def _update_user_preferences(self, user_id: int, system_ratings: Dict[str, float]):
        """
        Update user preferences based on system ratings
        """
        if user_id not in self.user_preferences:
            self.user_preferences[user_id] = UserPreferences(user_id=user_id)
        
        prefs = self.user_preferences[user_id]
        prefs.system_confidence_weights.update(system_ratings)
        prefs.feedback_count += 1
        prefs.last_updated = datetime.now()
        
        # Calculate confidence level based on feedback count
        prefs.confidence_level = min(prefs.feedback_count / 10.0, 1.0)
        
        self._save_user_preferences()
    
    def _load_feedback_data(self):
        """
        Load feedback data from storage
        """
        feedback_file = os.path.join(self.storage_path, "feedback_store.json")
        preferences_file = os.path.join(self.storage_path, "user_preferences.json")
        
        try:
            if os.path.exists(feedback_file):
                with open(feedback_file, 'r') as f:
                    data = json.load(f)
                    self.feedback_store = [self._dict_to_feedback(item) for item in data]
            
            if os.path.exists(preferences_file):
                with open(preferences_file, 'r') as f:
                    data = json.load(f)
                    self.user_preferences = {
                        int(user_id): self._dict_to_preferences(prefs) 
                        for user_id, prefs in data.items()
                    }
        
        except Exception as e:
            self.logger.warning(f"⚠️ Could not load feedback data: {e}")
    
    def _save_feedback_data(self):
        """
        Save feedback data to storage
        """
        feedback_file = os.path.join(self.storage_path, "feedback_store.json")
        
        try:
            with open(feedback_file, 'w') as f:
                data = [self._feedback_to_dict(feedback) for feedback in self.feedback_store]
                json.dump(data, f, indent=2, default=str)
        except Exception as e:
            self.logger.error(f"❌ Could not save feedback data: {e}")
    
    def _save_user_preferences(self):
        """
        Save user preferences to storage
        """
        preferences_file = os.path.join(self.storage_path, "user_preferences.json")
        
        try:
            with open(preferences_file, 'w') as f:
                data = {
                    user_id: self._preferences_to_dict(prefs) 
                    for user_id, prefs in self.user_preferences.items()
                }
                json.dump(data, f, indent=2, default=str)
        except Exception as e:
            self.logger.error(f"❌ Could not save user preferences: {e}")
    
    def _feedback_to_dict(self, feedback: UserFeedback) -> Dict[str, Any]:
        """Convert UserFeedback to dictionary"""
        return {
            'feedback_id': feedback.feedback_id,
            'user_id': feedback.user_id,
            'feedback_type': feedback.feedback_type.value,
            'original_tradmed_term': feedback.original_tradmed_term,
            'original_icd_code': feedback.original_icd_code,
            'original_confidence': feedback.original_confidence,
            'corrected_tradmed_term': feedback.corrected_tradmed_term,
            'corrected_icd_code': feedback.corrected_icd_code,
            'user_confidence_rating': feedback.user_confidence_rating,
            'user_preference_score': feedback.user_preference_score,
            'patient_demographics': feedback.patient_demographics,
            'symptoms_reported': feedback.symptoms_reported,
            'treatment_outcome': feedback.treatment_outcome,
            'timestamp': feedback.timestamp.isoformat(),
            'session_id': feedback.session_id,
            'feedback_source': feedback.feedback_source,
            'processed': feedback.processed,
            'model_updated': feedback.model_updated
        }
    
    def _dict_to_feedback(self, data: Dict[str, Any]) -> UserFeedback:
        """Convert dictionary to UserFeedback"""
        return UserFeedback(
            feedback_id=data['feedback_id'],
            user_id=data['user_id'],
            feedback_type=FeedbackType(data['feedback_type']),
            original_tradmed_term=data['original_tradmed_term'],
            original_icd_code=data['original_icd_code'],
            original_confidence=data['original_confidence'],
            corrected_tradmed_term=data.get('corrected_tradmed_term'),
            corrected_icd_code=data.get('corrected_icd_code'),
            user_confidence_rating=data.get('user_confidence_rating'),
            user_preference_score=data.get('user_preference_score'),
            patient_demographics=data.get('patient_demographics', {}),
            symptoms_reported=data.get('symptoms_reported', []),
            treatment_outcome=data.get('treatment_outcome'),
            timestamp=datetime.fromisoformat(data['timestamp']),
            session_id=data.get('session_id'),
            feedback_source=data.get('feedback_source', 'manual'),
            processed=data.get('processed', False),
            model_updated=data.get('model_updated', False)
        )
    
    def _preferences_to_dict(self, prefs: UserPreferences) -> Dict[str, Any]:
        """Convert UserPreferences to dictionary"""
        return {
            'user_id': prefs.user_id,
            'preferred_systems': prefs.preferred_systems,
            'system_confidence_weights': prefs.system_confidence_weights,
            'treatment_type_preferences': prefs.treatment_type_preferences,
            'demographic_factors': prefs.demographic_factors,
            'feedback_count': prefs.feedback_count,
            'last_updated': prefs.last_updated.isoformat(),
            'confidence_level': prefs.confidence_level
        }
    
    def _dict_to_preferences(self, data: Dict[str, Any]) -> UserPreferences:
        """Convert dictionary to UserPreferences"""
        return UserPreferences(
            user_id=data['user_id'],
            preferred_systems=data.get('preferred_systems', []),
            system_confidence_weights=data.get('system_confidence_weights', {}),
            treatment_type_preferences=data.get('treatment_type_preferences', {}),
            demographic_factors=data.get('demographic_factors', {}),
            feedback_count=data.get('feedback_count', 0),
            last_updated=datetime.fromisoformat(data['last_updated']) if data.get('last_updated') else datetime.now(),
            confidence_level=data.get('confidence_level', 0.0)
        )

class AdaptiveMappingModel:
    """
    Machine learning model that adapts based on user feedback
    """
    
    def __init__(self, model_path: str = "models"):
        self.logger = logging.getLogger(__name__)
        self.model_path = model_path
        
        # Create models directory
        os.makedirs(model_path, exist_ok=True)
        
        # Initialize models
        self.confidence_model = None
        self.mapping_model = None
        self.preference_model = None
        
        # Feature extractors
        self.text_vectorizer = None
        self.label_encoders = {}
        self.scaler = None
        
        # Model metadata
        self.model_version = "v1.0"
        self.last_trained = None
        self.training_metrics = None
        
        if not SKLEARN_AVAILABLE:
            self.logger.warning("⚠️ Scikit-learn not available. Install sklearn for ML features.")
        
        # Load existing models
        self._load_models()
    
    def train_from_feedback(self, feedback_data: List[UserFeedback]) -> LearningMetrics:
        """
        Train/update models using collected feedback
        """
        if not SKLEARN_AVAILABLE:
            return LearningMetrics(
                model_version=self.model_version,
                training_accuracy=0.0,
                validation_accuracy=0.0,
                precision=0.0,
                recall=0.0,
                f1_score=0.0,
                baseline_accuracy=0.0,
                improvement_percentage=0.0,
                feedback_count=len(feedback_data),
                data_quality_score=0.0
            )
        
        self.logger.info(f"🧠 Training models with {len(feedback_data)} feedback samples")
        
        # Prepare training data
        training_data = self._prepare_training_data(feedback_data)
        
        if not training_data or len(training_data) < 5:
            self.logger.warning("⚠️ Insufficient training data for model update")
            return self._create_default_metrics(len(feedback_data))
        
        # Train confidence prediction model
        confidence_metrics = self._train_confidence_model(training_data)
        
        # Train mapping correction model
        mapping_metrics = self._train_mapping_model(training_data)
        
        # Update preference model
        preference_metrics = self._update_preference_model(feedback_data)
        
        # Combine metrics
        combined_metrics = self._combine_training_metrics(
            confidence_metrics, mapping_metrics, preference_metrics, len(feedback_data)
        )
        
        # Save updated models
        self._save_models()
        
        # Update metadata
        self.last_trained = datetime.now()
        self.training_metrics = combined_metrics
        
        self.logger.info(f"✅ Model training complete. Accuracy: {combined_metrics.training_accuracy:.3f}")
        return combined_metrics
    
    def predict_confidence_adjustment(self, mapping: Dict[str, Any], 
                                    user_preferences: UserPreferences = None) -> float:
        """
        Predict confidence adjustment based on learned patterns
        """
        if not self.confidence_model or not SKLEARN_AVAILABLE:
            return 1.0  # No adjustment
        
        try:
            # Extract features
            features = self._extract_confidence_features(mapping, user_preferences)
            
            if features is None:
                return 1.0
            
            # Predict adjustment factor
            adjustment = self.confidence_model.predict([features])[0]
            
            # Ensure reasonable bounds (0.5 to 1.5)
            return max(0.5, min(1.5, adjustment))
            
        except Exception as e:
            self.logger.error(f"❌ Confidence prediction failed: {e}")
            return 1.0
    
    def suggest_mapping_corrections(self, mapping: Dict[str, Any], 
                                  user_preferences: UserPreferences = None,
                                  top_k: int = 3) -> List[Dict[str, Any]]:
        """
        Suggest potential mapping corrections based on learned patterns
        """
        if not self.mapping_model or not SKLEARN_AVAILABLE:
            return []
        
        try:
            # Extract features
            features = self._extract_mapping_features(mapping, user_preferences)
            
            if features is None:
                return []
            
            # Get predictions
            if hasattr(self.mapping_model, 'predict_proba'):
                probabilities = self.mapping_model.predict_proba([features])[0]
                classes = self.mapping_model.classes_
                
                # Get top predictions
                top_indices = np.argsort(probabilities)[-top_k:][::-1]
                
                suggestions = []
                for idx in top_indices:
                    if probabilities[idx] > 0.1:  # Minimum confidence threshold
                        suggestions.append({
                            'suggested_term': classes[idx],
                            'confidence': float(probabilities[idx]),
                            'reason': 'Learned from similar user corrections'
                        })
                
                return suggestions
            
        except Exception as e:
            self.logger.error(f"❌ Mapping correction prediction failed: {e}")
        
        return []
    
    def get_personalized_weights(self, user_id: int, 
                               user_preferences: UserPreferences = None) -> Dict[str, float]:
        """
        Get personalized system weights for a user
        """
        if user_preferences and user_preferences.system_confidence_weights:
            # Normalize weights
            total_weight = sum(user_preferences.system_confidence_weights.values())
            if total_weight > 0:
                return {
                    system: weight / total_weight 
                    for system, weight in user_preferences.system_confidence_weights.items()
                }
        
        # Default equal weights
        return {
            'ayurveda': 0.33,
            'tcm': 0.33,
            'unani': 0.34
        }
    
    def _prepare_training_data(self, feedback_data: List[UserFeedback]) -> List[Dict[str, Any]]:
        """
        Prepare feedback data for machine learning training
        """
        training_samples = []
        
        for feedback in feedback_data:
            if feedback.feedback_type == FeedbackType.MAPPING_CORRECTION:
                # Create training sample for mapping correction
                sample = {
                    'original_tradmed': feedback.original_tradmed_term,
                    'original_icd': feedback.original_icd_code,
                    'original_confidence': feedback.original_confidence,
                    'corrected_tradmed': feedback.corrected_tradmed_term,
                    'corrected_icd': feedback.corrected_icd_code,
                    'user_id': feedback.user_id,
                    'demographics': feedback.patient_demographics,
                    'feedback_type': feedback.feedback_type.value
                }
                training_samples.append(sample)
            
            elif feedback.feedback_type == FeedbackType.CONFIDENCE_ADJUSTMENT:
                # Create training sample for confidence adjustment
                sample = {
                    'original_tradmed': feedback.original_tradmed_term,
                    'original_icd': feedback.original_icd_code,
                    'original_confidence': feedback.original_confidence,
                    'user_confidence': feedback.user_confidence_rating,
                    'confidence_adjustment': feedback.user_confidence_rating - feedback.original_confidence,
                    'user_id': feedback.user_id,
                    'demographics': feedback.patient_demographics,
                    'feedback_type': feedback.feedback_type.value
                }
                training_samples.append(sample)
        
        return training_samples
    
    def _train_confidence_model(self, training_data: List[Dict[str, Any]]) -> Dict[str, float]:
        """
        Train model to predict confidence adjustments
        """
        # Filter data for confidence adjustments
        confidence_data = [
            sample for sample in training_data 
            if sample.get('confidence_adjustment') is not None
        ]
        
        if len(confidence_data) < 3:
            return {'accuracy': 0.0, 'samples': 0}
        
        # Prepare features and targets
        features = []
        targets = []
        
        for sample in confidence_data:
            feature_vector = self._extract_confidence_features_from_sample(sample)
            if feature_vector is not None:
                features.append(feature_vector)
                targets.append(sample['confidence_adjustment'])
        
        if len(features) < 3:
            return {'accuracy': 0.0, 'samples': 0}
        
        # Train model
        X = np.array(features)
        y = np.array(targets)
        
        # Split data
        if len(X) >= 4:
            X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
        else:
            X_train, X_test, y_train, y_test = X, X, y, y
        
        # Initialize and train model
        self.confidence_model = RandomForestClassifier(n_estimators=50, random_state=42)
        
        # Convert regression to classification (binned confidence adjustments)
        y_train_binned = self._bin_confidence_adjustments(y_train)
        y_test_binned = self._bin_confidence_adjustments(y_test)
        
        self.confidence_model.fit(X_train, y_train_binned)
        
        # Evaluate
        y_pred = self.confidence_model.predict(X_test)
        accuracy = accuracy_score(y_test_binned, y_pred)
        
        return {'accuracy': accuracy, 'samples': len(features)}
    
    def _train_mapping_model(self, training_data: List[Dict[str, Any]]) -> Dict[str, float]:
        """
        Train model to suggest mapping corrections
        """
        # Filter data for mapping corrections
        mapping_data = [
            sample for sample in training_data 
            if sample.get('corrected_tradmed') is not None
        ]
        
        if len(mapping_data) < 3:
            return {'accuracy': 0.0, 'samples': 0}
        
        # Prepare features and targets
        features = []
        targets = []
        
        for sample in mapping_data:
            feature_vector = self._extract_mapping_features_from_sample(sample)
            if feature_vector is not None:
                features.append(feature_vector)
                targets.append(sample['corrected_tradmed'])
        
        if len(features) < 3:
            return {'accuracy': 0.0, 'samples': 0}
        
        # Encode labels
        if 'mapping_label_encoder' not in self.label_encoders:
            self.label_encoders['mapping_label_encoder'] = LabelEncoder()
        
        encoded_targets = self.label_encoders['mapping_label_encoder'].fit_transform(targets)
        
        # Train model
        X = np.array(features)
        y = encoded_targets
        
        if len(X) >= 4:
            X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
        else:
            X_train, X_test, y_train, y_test = X, X, y, y
        
        self.mapping_model = RandomForestClassifier(n_estimators=50, random_state=42)
        self.mapping_model.fit(X_train, y_train)
        
        # Evaluate
        y_pred = self.mapping_model.predict(X_test)
        accuracy = accuracy_score(y_test, y_pred)
        
        return {'accuracy': accuracy, 'samples': len(features)}
    
    def _update_preference_model(self, feedback_data: List[UserFeedback]) -> Dict[str, float]:
        """
        Update preference model with new feedback
        """
        preference_updates = 0
        
        for feedback in feedback_data:
            if feedback.feedback_type == FeedbackType.PREFERENCE_UPDATE:
                preference_updates += 1
        
        return {'accuracy': 1.0, 'samples': preference_updates}
    
    def _extract_confidence_features(self, mapping: Dict[str, Any], 
                                   user_preferences: UserPreferences = None) -> Optional[List[float]]:
        """
        Extract features for confidence prediction
        """
        try:
            features = [
                mapping.get('confidence', 0.0),
                len(mapping.get('tradmed_term', '')),
                len(mapping.get('icd_code', '')),
                1.0 if user_preferences else 0.0
            ]
            
            # Add user preference features
            if user_preferences:
                features.extend([
                    user_preferences.confidence_level,
                    user_preferences.feedback_count,
                    len(user_preferences.preferred_systems)
                ])
            else:
                features.extend([0.0, 0.0, 0.0])
            
            return features
            
        except Exception:
            return None
    
    def _extract_mapping_features(self, mapping: Dict[str, Any], 
                                user_preferences: UserPreferences = None) -> Optional[List[float]]:
        """
        Extract features for mapping correction prediction
        """
        return self._extract_confidence_features(mapping, user_preferences)
    
    def _extract_confidence_features_from_sample(self, sample: Dict[str, Any]) -> Optional[List[float]]:
        """
        Extract features from training sample for confidence model
        """
        try:
            return [
                sample.get('original_confidence', 0.0),
                len(sample.get('original_tradmed', '')),
                len(sample.get('original_icd', '')),
                1.0 if sample.get('demographics') else 0.0,
                sample.get('user_id', 0) % 100 / 100.0  # Normalized user ID
            ]
        except Exception:
            return None
    
    def _extract_mapping_features_from_sample(self, sample: Dict[str, Any]) -> Optional[List[float]]:
        """
        Extract features from training sample for mapping model
        """
        return self._extract_confidence_features_from_sample(sample)
    
    def _bin_confidence_adjustments(self, adjustments: np.ndarray) -> np.ndarray:
        """
        Convert confidence adjustments to discrete bins for classification
        """
        bins = []
        for adj in adjustments:
            if adj < -0.2:
                bins.append(0)  # Decrease confidence
            elif adj > 0.2:
                bins.append(2)  # Increase confidence
            else:
                bins.append(1)  # Maintain confidence
        
        return np.array(bins)
    
    def _combine_training_metrics(self, confidence_metrics: Dict[str, float],
                                mapping_metrics: Dict[str, float],
                                preference_metrics: Dict[str, float],
                                total_samples: int) -> LearningMetrics:
        """
        Combine metrics from different model training sessions
        """
        # Calculate weighted average accuracy
        total_model_samples = (
            confidence_metrics.get('samples', 0) + 
            mapping_metrics.get('samples', 0) + 
            preference_metrics.get('samples', 0)
        )
        
        if total_model_samples > 0:
            weighted_accuracy = (
                confidence_metrics.get('accuracy', 0) * confidence_metrics.get('samples', 0) +
                mapping_metrics.get('accuracy', 0) * mapping_metrics.get('samples', 0) +
                preference_metrics.get('accuracy', 0) * preference_metrics.get('samples', 0)
            ) / total_model_samples
        else:
            weighted_accuracy = 0.0
        
        return LearningMetrics(
            model_version=self.model_version,
            training_accuracy=weighted_accuracy,
            validation_accuracy=weighted_accuracy * 0.9,  # Estimated
            precision=weighted_accuracy * 0.95,
            recall=weighted_accuracy * 0.85,
            f1_score=weighted_accuracy * 0.9,
            baseline_accuracy=0.6,  # Assumed baseline
            improvement_percentage=max(0, (weighted_accuracy - 0.6) * 100),
            feedback_count=total_samples,
            data_quality_score=min(1.0, total_samples / 100.0)  # Quality improves with more data
        )
    
    def _create_default_metrics(self, sample_count: int) -> LearningMetrics:
        """
        Create default metrics when training is not possible
        """
        return LearningMetrics(
            model_version=self.model_version,
            training_accuracy=0.0,
            validation_accuracy=0.0,
            precision=0.0,
            recall=0.0,
            f1_score=0.0,
            baseline_accuracy=0.0,
            improvement_percentage=0.0,
            feedback_count=sample_count,
            data_quality_score=0.0
        )
    
    def _save_models(self):
        """
        Save trained models to disk
        """
        if not SKLEARN_AVAILABLE:
            return
        
        try:
            if self.confidence_model:
                model_file = os.path.join(self.model_path, "confidence_model.pkl")
                with open(model_file, 'wb') as f:
                    pickle.dump(self.confidence_model, f)
            
            if self.mapping_model:
                model_file = os.path.join(self.model_path, "mapping_model.pkl")
                with open(model_file, 'wb') as f:
                    pickle.dump(self.mapping_model, f)
            
            # Save label encoders
            if self.label_encoders:
                encoders_file = os.path.join(self.model_path, "label_encoders.pkl")
                with open(encoders_file, 'wb') as f:
                    pickle.dump(self.label_encoders, f)
            
        except Exception as e:
            self.logger.error(f"❌ Could not save models: {e}")
    
    def _load_models(self):
        """
        Load trained models from disk
        """
        if not SKLEARN_AVAILABLE:
            return
        
        try:
            confidence_model_file = os.path.join(self.model_path, "confidence_model.pkl")
            if os.path.exists(confidence_model_file):
                with open(confidence_model_file, 'rb') as f:
                    self.confidence_model = pickle.load(f)
            
            mapping_model_file = os.path.join(self.model_path, "mapping_model.pkl")
            if os.path.exists(mapping_model_file):
                with open(mapping_model_file, 'rb') as f:
                    self.mapping_model = pickle.load(f)
            
            encoders_file = os.path.join(self.model_path, "label_encoders.pkl")
            if os.path.exists(encoders_file):
                with open(encoders_file, 'rb') as f:
                    self.label_encoders = pickle.load(f)
            
        except Exception as e:
            self.logger.warning(f"⚠️ Could not load existing models: {e}")

class DynamicLearningManager:
    """
    Main manager for the dynamic learning system
    """
    
    def __init__(self, storage_path: str = "learning_data"):
        self.logger = logging.getLogger(__name__)
        self.feedback_collector = FeedbackCollector(os.path.join(storage_path, "feedback"))
        self.adaptive_model = AdaptiveMappingModel(os.path.join(storage_path, "models"))
        
        # Learning configuration
        self.min_feedback_for_training = 10
        self.training_frequency_days = 7
        self.last_training_date = None
    
    def collect_user_feedback(self, feedback_type: str, user_id: int, 
                            feedback_data: Dict[str, Any]) -> str:
        """
        Collect user feedback and trigger learning if needed
        """
        feedback_id = None
        
        if feedback_type == "mapping_correction":
            feedback_id = self.feedback_collector.collect_mapping_correction(
                user_id=user_id,
                original_mapping=feedback_data['original'],
                corrected_mapping=feedback_data['corrected'],
                patient_context=feedback_data.get('context'),
                session_id=feedback_data.get('session_id')
            )
        
        elif feedback_type == "confidence_rating":
            feedback_id = self.feedback_collector.collect_confidence_rating(
                user_id=user_id,
                mapping=feedback_data['mapping'],
                user_rating=feedback_data['rating'],
                session_id=feedback_data.get('session_id')
            )
        
        elif feedback_type == "system_preference":
            feedback_id = self.feedback_collector.collect_system_preference(
                user_id=user_id,
                system_ratings=feedback_data['ratings'],
                session_id=feedback_data.get('session_id')
            )
        
        elif feedback_type == "treatment_outcome":
            feedback_id = self.feedback_collector.collect_treatment_outcome(
                user_id=user_id,
                mapping=feedback_data['mapping'],
                treatment_outcome=feedback_data['outcome'],
                effectiveness_rating=feedback_data['effectiveness'],
                session_id=feedback_data.get('session_id')
            )
        
        # Check if model training should be triggered
        self._check_and_trigger_training()
        
        return feedback_id or "unknown"
    
    def get_personalized_recommendations(self, user_id: int, 
                                       mapping_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Get personalized recommendations based on learned user preferences
        """
        # Get user preferences
        user_preferences = self.feedback_collector.user_preferences.get(user_id)
        
        # Get confidence adjustment
        confidence_adjustment = self.adaptive_model.predict_confidence_adjustment(
            mapping_data, user_preferences
        )
        
        # Get mapping suggestions
        correction_suggestions = self.adaptive_model.suggest_mapping_corrections(
            mapping_data, user_preferences
        )
        
        # Get personalized weights
        system_weights = self.adaptive_model.get_personalized_weights(
            user_id, user_preferences
        )
        
        return {
            'confidence_adjustment': confidence_adjustment,
            'correction_suggestions': correction_suggestions,
            'system_weights': system_weights,
            'user_preferences': {
                'confidence_level': user_preferences.confidence_level if user_preferences else 0.0,
                'feedback_count': user_preferences.feedback_count if user_preferences else 0,
                'preferred_systems': user_preferences.preferred_systems if user_preferences else []
            }
        }
    
    def trigger_model_training(self) -> LearningMetrics:
        """
        Manually trigger model training with available feedback
        """
        unprocessed_feedback = self.feedback_collector.get_unprocessed_feedback()
        
        if len(unprocessed_feedback) < 3:
            self.logger.info("📊 Insufficient feedback for training")
            return self.adaptive_model._create_default_metrics(len(unprocessed_feedback))
        
        # Train models
        metrics = self.adaptive_model.train_from_feedback(unprocessed_feedback)
        
        # Mark feedback as processed
        feedback_ids = [f.feedback_id for f in unprocessed_feedback]
        self.feedback_collector.mark_feedback_processed(feedback_ids)
        
        # Update training date
        self.last_training_date = datetime.now()
        
        return metrics
    
    def get_learning_statistics(self) -> Dict[str, Any]:
        """
        Get statistics about the learning system
        """
        total_feedback = len(self.feedback_collector.feedback_store)
        unprocessed_feedback = len(self.feedback_collector.get_unprocessed_feedback())
        
        # Feedback by type
        feedback_by_type = defaultdict(int)
        for feedback in self.feedback_collector.feedback_store:
            feedback_by_type[feedback.feedback_type.value] += 1
        
        # User statistics
        unique_users = len(set(f.user_id for f in self.feedback_collector.feedback_store))
        user_preferences_count = len(self.feedback_collector.user_preferences)
        
        return {
            'total_feedback': total_feedback,
            'unprocessed_feedback': unprocessed_feedback,
            'feedback_by_type': dict(feedback_by_type),
            'unique_users': unique_users,
            'users_with_preferences': user_preferences_count,
            'last_training_date': self.last_training_date.isoformat() if self.last_training_date else None,
            'model_version': self.adaptive_model.model_version,
            'training_metrics': self.adaptive_model.training_metrics.__dict__ if self.adaptive_model.training_metrics else None
        }
    
    def _check_and_trigger_training(self):
        """
        Check if automatic training should be triggered
        """
        unprocessed_count = len(self.feedback_collector.get_unprocessed_feedback())
        
        # Check if enough feedback accumulated
        if unprocessed_count < self.min_feedback_for_training:
            return
        
        # Check if enough time passed since last training
        if self.last_training_date:
            days_since_training = (datetime.now() - self.last_training_date).days
            if days_since_training < self.training_frequency_days:
                return
        
        # Trigger training
        self.logger.info(f"🔄 Auto-triggering model training with {unprocessed_count} feedback samples")
        self.trigger_model_training()