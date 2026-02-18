# -*- coding: utf-8 -*-
"""
Simple Prediction API
Easy-to-use interface for auto-mapping and reverse lookup predictions
Can be imported into the main Flask app
"""

import os
import sys

# Add TRAIN directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'TRAIN'))

from TRAIN.utils.model_manager import TRADMEDModelManager
from TRAIN.models.reverse_lookup_model import ReverseLookupModel
from TRAIN.models.audit_predictor import AuditPredictor
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class PredictionAPI:
    """Simple API for TRADMED-ICD11 predictions"""
    
    def __init__(self, models_dir='./TRAIN/saved_models/'):
        self.models_dir = models_dir
        self.model_manager = None
        self.reverse_lookup = None
        self.audit_predictor = None
        self._loaded = False
    
    def load_models(self):
        """Load all trained models"""
        logger.info("Loading prediction models...")
        # Load auto-mapping models (optional)
        try:
            self.model_manager = TRADMEDModelManager(models_dir=self.models_dir)
            self.model_manager.load_complete_pipeline(version='latest')
            logger.info("✅ Auto-mapping models loaded")
        except Exception as e:
            logger.warning(f"⚠️ Auto-mapping models could not be loaded: {e}")
            self.model_manager = None

        # Load reverse lookup model if available
        try:
            reverse_path = os.path.join(self.models_dir, 'reverse_lookup_model.pkl')
            if os.path.exists(reverse_path):
                self.reverse_lookup = ReverseLookupModel()
                self.reverse_lookup.load_model(reverse_path)
                logger.info("✅ Reverse lookup model loaded")
            else:
                logger.info("ℹ️ Reverse lookup model file not found, skipping")
        except Exception as e:
            logger.warning(f"⚠️ Reverse lookup model could not be loaded: {e}")
            self.reverse_lookup = None

        # Load audit predictor if available
        try:
            audit_path = os.path.join(self.models_dir, 'audit_predictor.pkl')
            if os.path.exists(audit_path):
                self.audit_predictor = AuditPredictor()
                self.audit_predictor.load_model(audit_path)
                logger.info("✅ Audit predictor loaded")
            else:
                logger.info("ℹ️ Audit predictor file not found, skipping")
        except Exception as e:
            logger.warning(f"⚠️ Audit predictor could not be loaded: {e}")
            self.audit_predictor = None

        # Mark as loaded if at least one component is available
        self._loaded = any([self.model_manager is not None, self.reverse_lookup is not None, self.audit_predictor is not None])
        if self._loaded:
            logger.info("✅ At least one model component is available")
            return True
        else:
            logger.error("❌ No model components were loaded")
            return False
    
    def predict_icd(self, tradmed_term, symptoms='', description='', top_k=5):
        """
        Predict ICD-11 codes for a TRADMED term
        
        Args:
            tradmed_term: TRADMED term name
            symptoms: Common symptoms (optional)
            description: Description of condition (optional)
            top_k: Number of top predictions to return
            
        Returns:
            List of predictions with ICD codes, confidence scores, and details
        """
        if not self._loaded or not self.model_manager:
            raise RuntimeError("Models not loaded. Call load_models() first.")
        
        try:
            predictions = self.model_manager.predict_single(
                tradmed_term=tradmed_term,
                symptoms=symptoms,
                description=description,
                top_k=top_k
            )
            return {
                'status': 'success',
                'tradmed_term': tradmed_term,
                'predictions': predictions
            }
        except Exception as e:
            logger.error(f"Error in predict_icd: {e}")
            return {
                'status': 'error',
                'error': str(e),
                'tradmed_term': tradmed_term
            }
    
    def predict_tradmed(self, icd_code, top_k=5, system_filter=None):
        """
        Predict TRADMED terms for an ICD-11 code (Reverse Lookup)
        
        Args:
            icd_code: ICD-11 code
            top_k: Number of top predictions to return
            system_filter: Optional filter by system (Ayurveda/Siddha/Unani/Yoga)
            
        Returns:
            List of TRADMED terms with confidence scores and details
        """
        if not self._loaded or not self.reverse_lookup:
            raise RuntimeError("Reverse lookup model not loaded.")
        
        try:
            if system_filter:
                results = self.reverse_lookup.get_tradmed_by_system(
                    icd_code, system=system_filter, top_k=top_k
                )
            else:
                results = self.reverse_lookup.predict_tradmed_from_icd(
                    icd_code, top_k=top_k
                )
            
            return {
                'status': 'success',
                'icd_code': icd_code,
                'results': results
            }
        except Exception as e:
            logger.error(f"Error in predict_tradmed: {e}")
            return {
                'status': 'error',
                'error': str(e),
                'icd_code': icd_code
            }
    
    def predict_audit(self, mapping_data):
        """
        Predict audit outcome for a mapping
        
        Args:
            mapping_data: Dictionary with mapping details:
                - Tradmed_Term
                - Tradmed_System
                - ICD_Code
                - ICD_Name
                - Similarity_Score
                - Context
                - Evidence_Source
                - Generated_Note (optional)
                
        Returns:
            Audit prediction with quality, confidence, approval, and recommendations
        """
        if not self._loaded or not self.audit_predictor:
            raise RuntimeError("Audit predictor not loaded.")
        
        try:
            result = self.audit_predictor.predict_audit_outcome(mapping_data)
            return {
                'status': 'success',
                'prediction': result
            }
        except Exception as e:
            logger.error(f"Error in predict_audit: {e}")
            return {
                'status': 'error',
                'error': str(e)
            }
    
    def get_model_info(self):
        """Get information about loaded models"""
        if not self._loaded:
            return {'status': 'not_loaded'}
        
        info = {
            'status': 'loaded',
            'auto_mapping': None,
            'reverse_lookup': None,
            'audit_predictor': None
        }
        
        if self.model_manager:
            info['auto_mapping'] = self.model_manager.get_model_info()
        
        if self.reverse_lookup:
            info['reverse_lookup'] = {
                'is_fitted': self.reverse_lookup.is_fitted,
                'tradmed_terms': len(self.reverse_lookup.tradmed_df) if self.reverse_lookup.tradmed_df is not None else 0,
                'icd_codes': len(self.reverse_lookup.icd_df) if self.reverse_lookup.icd_df is not None else 0
            }
        
        if self.audit_predictor:
            info['audit_predictor'] = {
                'is_fitted': self.audit_predictor.is_fitted,
                'features': len(self.audit_predictor.feature_names) if self.audit_predictor.feature_names else 0
            }
        
        return info


# Global API instance
_api_instance = None

def get_api():
    """Get or create the global API instance"""
    global _api_instance
    if _api_instance is None:
        _api_instance = PredictionAPI()
        _api_instance.load_models()
    return _api_instance


# Convenience functions for Flask integration
def predict_icd_for_tradmed(tradmed_term, symptoms='', description='', top_k=5):
    """Convenience function: Predict ICD-11 codes"""
    api = get_api()
    return api.predict_icd(tradmed_term, symptoms, description, top_k)

def predict_tradmed_for_icd(icd_code, top_k=5, system_filter=None):
    """Convenience function: Predict TRADMED terms (reverse lookup)"""
    api = get_api()
    return api.predict_tradmed(icd_code, top_k, system_filter)

def predict_mapping_audit(mapping_data):
    """Convenience function: Predict audit outcome"""
    api = get_api()
    return api.predict_audit(mapping_data)


if __name__ == "__main__":
    # Test the API
    print("🧪 Testing Prediction API\n")
    
    api = PredictionAPI()
    
    if api.load_models():
        print("\n" + "="*80)
        print("Test 1: Auto-Mapping (TRADMED → ICD-11)")
        print("="*80)
        result = api.predict_icd(
            tradmed_term='Jwara',
            symptoms='fever, body ache',
            description='Common fever condition',
            top_k=3
        )
        print(f"Status: {result['status']}")
        if result['status'] == 'success':
            print(f"Top prediction: {result['predictions'][0]['icd_code']} "
                  f"(confidence: {result['predictions'][0]['confidence']:.4f})")
        
        print("\n" + "="*80)
        print("Test 2: Reverse Lookup (ICD-11 → TRADMED)")
        print("="*80)
        result = api.predict_tradmed('A00.0', top_k=3)
        print(f"Status: {result['status']}")
        if result['status'] == 'success' and result['results']:
            print(f"Top match: {result['results'][0]['tradmed_term']} "
                  f"({result['results'][0]['system']}) "
                  f"confidence: {result['results'][0]['confidence']:.4f}")
        
        print("\n" + "="*80)
        print("Test 3: Audit Prediction")
        print("="*80)
        mapping = {
            'Tradmed_Term': 'Jwara',
            'Tradmed_System': 'Ayurveda',
            'ICD_Code': 'A00.0',
            'ICD_Name': 'Cholera',
            'Similarity_Score': 0.75,
            'Context': 'symptom-based',
            'Evidence_Source': 'Clinical literature'
        }
        result = api.predict_audit(mapping)
        print(f"Status: {result['status']}")
        if result['status'] == 'success':
            pred = result['prediction']
            print(f"Quality: {pred['quality']['prediction']}")
            print(f"Approval: {pred['approval']['prediction']}")
            print(f"Confidence: {pred['confidence_score']:.4f}")
        
        print("\n" + "="*80)
        print("Test 4: Model Info")
        print("="*80)
        info = api.get_model_info()
        print(f"Status: {info['status']}")
        if info['auto_mapping']:
            print(f"Auto-mapping version: {info['auto_mapping']['version']}")
            print(f"ICD classes: {info['auto_mapping']['n_icd_classes']}")
        
        print("\n✅ All tests completed!")
    else:
        print("❌ Failed to load models")
