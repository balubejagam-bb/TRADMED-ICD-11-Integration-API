"""
FHIR R4 utilities for TRADMED-ICD11 mapping
Provides functions to create and validate FHIR resources
"""

import json
import uuid
from datetime import datetime
from typing import Dict, List, Any, Optional


class FHIRUtils:
    """Utility class for FHIR R4 resource creation and management"""
    
    BASE_URL = "https://tradmed-icd11.org/fhir"
    TRADMED_SYSTEM_URL = "https://tradmed-icd11.org/fhir/CodeSystem/tradmed"
    ICD11_SYSTEM_URL = "https://id.who.int/icd/release/11/2023-01"
    
    @classmethod
    def create_concept_map(cls, mapping_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a FHIR ConceptMap resource for TRADMED to ICD-11 mapping"""
        
        concept_map = {
            "resourceType": "ConceptMap",
            "id": f"tradmed-icd11-{mapping_data.get('mapping_id', str(uuid.uuid4()))}",
            "url": f"{cls.BASE_URL}/ConceptMap/tradmed-icd11-{mapping_data.get('mapping_id')}",
            "identifier": [
                {
                    "system": f"{cls.BASE_URL}/identifier",
                    "value": f"mapping-{mapping_data.get('mapping_id')}"
                }
            ],
            "version": "1.0.0",
            "name": "TRADMEDToICD11Mapping",
            "title": "Traditional Medicine to ICD-11 Concept Mapping",
            "status": "active",
            "experimental": False,
            "date": datetime.now().isoformat(),
            "publisher": "TRADMED-ICD11 Integration System",
            "description": f"Concept mapping between Traditional Medicine term '{mapping_data.get('tradmed_term')}' and ICD-11 classification",
            "purpose": "To provide standardized mapping between traditional medicine concepts and ICD-11 for interoperability",
            "sourceUri": cls.TRADMED_SYSTEM_URL,
            "targetUri": cls.ICD11_SYSTEM_URL,
            "group": [
                {
                    "source": cls.TRADMED_SYSTEM_URL,
                    "target": cls.ICD11_SYSTEM_URL,
                    "element": [
                        {
                            "code": mapping_data.get('tradmed_term', '').replace(' ', '_').lower(),
                            "display": mapping_data.get('tradmed_term'),
                            "target": [
                                {
                                    "code": mapping_data.get('icd11_code'),
                                    "display": mapping_data.get('icd11_name'),
                                    "equivalence": cls._get_equivalence_type(mapping_data.get('mapping_type')),
                                    "comment": mapping_data.get('reasoning', ''),
                                    "extension": [
                                        {
                                            "url": f"{cls.BASE_URL}/StructureDefinition/mapping-confidence",
                                            "valueDecimal": mapping_data.get('confidence_score', 0.5)
                                        }
                                    ]
                                }
                            ]
                        }
                    ]
                }
            ]
        }
        
        return concept_map
    
    @classmethod
    def create_code_system(cls, system_type: str = "tradmed") -> Dict[str, Any]:
        """Create a FHIR CodeSystem resource for TRADMED or ICD-11"""
        
        if system_type == "tradmed":
            code_system = {
                "resourceType": "CodeSystem",
                "id": "tradmed-terminology",
                "url": cls.TRADMED_SYSTEM_URL,
                "identifier": [
                    {
                        "system": f"{cls.BASE_URL}/identifier",
                        "value": "tradmed-codes"
                    }
                ],
                "version": "2023.1",
                "name": "TraditionalMedicineCodeSystem",
                "title": "Traditional Medicine Code System",
                "status": "active",
                "experimental": False,
                "date": datetime.now().isoformat(),
                "publisher": "TRADMED-ICD11 Integration System",
                "description": "Code system for Traditional Medicine terms including Ayurveda, Siddha, Unani, and Yoga concepts",
                "caseSensitive": False,
                "content": "example",
                "count": 1000,  # Placeholder count
                "property": [
                    {
                        "code": "system",
                        "uri": f"{cls.BASE_URL}/property/system",
                        "description": "Traditional medicine system (ayurveda, siddha, unani, yoga)",
                        "type": "string"
                    },
                    {
                        "code": "term-type",
                        "uri": f"{cls.BASE_URL}/property/term-type",
                        "description": "Type of term (disease, symptom, treatment, practice)",
                        "type": "string"
                    }
                ]
            }
        else:  # ICD-11
            code_system = {
                "resourceType": "CodeSystem",
                "id": "icd11-who",
                "url": cls.ICD11_SYSTEM_URL,
                "version": "2023-01",
                "name": "ICD11",
                "title": "International Classification of Diseases 11th Revision",
                "status": "active",
                "experimental": False,
                "date": datetime.now().isoformat(),
                "publisher": "World Health Organization",
                "description": "The 11th revision of the International Classification of Diseases",
                "caseSensitive": True,
                "content": "not-present"
            }
        
        return code_system
    
    @classmethod
    def create_value_set(cls, system_type: str, concepts: List[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Create a FHIR ValueSet resource"""
        
        value_set_id = f"{system_type}-concepts"
        
        value_set = {
            "resourceType": "ValueSet",
            "id": value_set_id,
            "url": f"{cls.BASE_URL}/ValueSet/{value_set_id}",
            "identifier": [
                {
                    "system": f"{cls.BASE_URL}/identifier",
                    "value": value_set_id
                }
            ],
            "version": "1.0.0",
            "name": f"{system_type.upper()}ConceptValueSet",
            "title": f"{system_type.upper()} Concept Value Set",
            "status": "active",
            "experimental": False,
            "date": datetime.now().isoformat(),
            "publisher": "TRADMED-ICD11 Integration System",
            "description": f"Value set containing {system_type} concepts for mapping purposes",
            "compose": {
                "include": [
                    {
                        "system": cls.TRADMED_SYSTEM_URL if system_type == "tradmed" else cls.ICD11_SYSTEM_URL
                    }
                ]
            }
        }
        
        # Add specific concepts if provided
        if concepts:
            value_set["compose"]["include"][0]["concept"] = [
                {
                    "code": concept.get("code"),
                    "display": concept.get("display")
                }
                for concept in concepts
            ]
        
        return value_set
    
    @classmethod
    def create_structure_definition(cls) -> Dict[str, Any]:
        """Create StructureDefinition for mapping confidence extension"""
        
        structure_def = {
            "resourceType": "StructureDefinition",
            "id": "mapping-confidence",
            "url": f"{cls.BASE_URL}/StructureDefinition/mapping-confidence",
            "version": "1.0.0",
            "name": "MappingConfidence",
            "title": "Mapping Confidence Score",
            "status": "active",
            "experimental": False,
            "date": datetime.now().isoformat(),
            "publisher": "TRADMED-ICD11 Integration System",
            "description": "Extension to capture confidence score for concept mappings",
            "fhirVersion": "4.0.1",
            "kind": "complex-type",
            "abstract": False,
            "context": [
                {
                    "type": "element",
                    "expression": "ConceptMap.group.element.target"
                }
            ],
            "type": "Extension",
            "baseDefinition": "http://hl7.org/fhir/StructureDefinition/Extension",
            "derivation": "constraint",
            "differential": {
                "element": [
                    {
                        "id": "Extension",
                        "path": "Extension",
                        "short": "Mapping confidence score",
                        "definition": "Confidence score for the mapping between concepts (0.0 to 1.0)"
                    },
                    {
                        "id": "Extension.url",
                        "path": "Extension.url",
                        "fixedUri": f"{cls.BASE_URL}/StructureDefinition/mapping-confidence"
                    },
                    {
                        "id": "Extension.value[x]",
                        "path": "Extension.value[x]",
                        "type": [
                            {
                                "code": "decimal"
                            }
                        ],
                        "min": 0.0,
                        "max": 1.0
                    }
                ]
            }
        }
        
        return structure_def
    
    @classmethod
    def create_bundle(cls, resources: List[Dict[str, Any]], bundle_type: str = "collection") -> Dict[str, Any]:
        """Create a FHIR Bundle containing multiple resources"""
        
        bundle = {
            "resourceType": "Bundle",
            "id": str(uuid.uuid4()),
            "type": bundle_type,
            "timestamp": datetime.now().isoformat(),
            "total": len(resources),
            "entry": []
        }
        
        for resource in resources:
            entry = {
                "resource": resource
            }
            
            # Add fullUrl if resource has id
            if resource.get("id"):
                entry["fullUrl"] = f"{cls.BASE_URL}/{resource['resourceType']}/{resource['id']}"
            
            bundle["entry"].append(entry)
        
        return bundle
    
    @classmethod
    def validate_fhir_resource(cls, resource: Dict[str, Any]) -> Dict[str, Any]:
        """Basic validation of FHIR resource structure"""
        
        validation_result = {
            "valid": True,
            "errors": [],
            "warnings": []
        }
        
        # Check required fields
        if not resource.get("resourceType"):
            validation_result["valid"] = False
            validation_result["errors"].append("Missing required field: resourceType")
        
        # Resource-specific validation
        resource_type = resource.get("resourceType")
        
        if resource_type == "ConceptMap":
            required_fields = ["url", "status", "sourceUri", "targetUri"]
            for field in required_fields:
                if not resource.get(field):
                    validation_result["errors"].append(f"ConceptMap missing required field: {field}")
        
        elif resource_type == "CodeSystem":
            required_fields = ["url", "status", "content"]
            for field in required_fields:
                if not resource.get(field):
                    validation_result["errors"].append(f"CodeSystem missing required field: {field}")
        
        elif resource_type == "ValueSet":
            required_fields = ["url", "status"]
            for field in required_fields:
                if not resource.get(field):
                    validation_result["errors"].append(f"ValueSet missing required field: {field}")
        
        if validation_result["errors"]:
            validation_result["valid"] = False
        
        return validation_result
    
    @classmethod
    def _get_equivalence_type(cls, mapping_type: str) -> str:
        """Convert mapping type to FHIR equivalence code"""
        
        equivalence_map = {
            "direct": "equivalent",
            "indirect": "wider",
            "suggested": "relatedto",
            "symptomatic": "relatedto",
            "treatment-based": "relatedto",
            "manual": "equivalent"
        }
        
        return equivalence_map.get(mapping_type, "relatedto")
    
    @classmethod
    def export_to_json(cls, resource: Dict[str, Any], pretty: bool = True) -> str:
        """Export FHIR resource to JSON string"""
        
        if pretty:
            return json.dumps(resource, indent=2, ensure_ascii=False)
        else:
            return json.dumps(resource, ensure_ascii=False)
    
    @classmethod
    def import_from_json(cls, json_str: str) -> Dict[str, Any]:
        """Import FHIR resource from JSON string"""
        
        try:
            return json.loads(json_str)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON format: {str(e)}")
