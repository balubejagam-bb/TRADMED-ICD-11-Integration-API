"""Structured knowledge base for Traditional Medicine systems."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class KnowledgeSection:
    identifier: str
    title: str
    icon: str
    origin: str
    philosophy: str
    highlights: List[Dict[str, List[str]]]


KNOWLEDGE_DATA: Dict[str, object] = {
    "systems": [
        KnowledgeSection(
            identifier="ayurveda",
            title="Ayurveda (The Science of Life)",
            icon="AY",
            origin="Ancient India (~5000 BCE)",
            philosophy="Balance of three doshas (Vata, Pitta, Kapha)",
            highlights=[
                {
                    "Dosha System": [
                        "Vata (Air + Ether) - governs movement and the nervous system",
                        "Pitta (Fire + Water) - oversees metabolism and transformation",
                        "Kapha (Earth + Water) - maintains structure and lubrication"
                    ]
                },
                {
                    "Treatments": [
                        "Panchakarma five-step detoxification",
                        "Extensive herbal pharmacopeia (600+ medicinal plants)",
                        "Diet and lifestyle protocols (Ahara-Vihara)",
                        "Yoga and meditation integration",
                        "Rasayana rejuvenation therapy"
                    ]
                },
                {
                    "Diagnostic Methods": [
                        "Ashtavidha Pariksha (eight-fold examination)",
                        "Nadi Pariksha (pulse diagnosis)",
                        "Prakriti analysis (body constitution assessment)"
                    ]
                }
            ]
        ),
        KnowledgeSection(
            identifier="siddha",
            title="Siddha Medicine",
            icon="SD",
            origin="Tamil Nadu, South India",
            philosophy="Balance of three humors (Vatham, Pitham, Kapham)",
            highlights=[
                {
                    "Humoral System": [
                        "Vatham (Air) - regulates nervous functions",
                        "Pitham (Fire) - manages metabolic processes",
                        "Kapham (Earth + Water) - supports structural integrity"
                    ]
                },
                {
                    "Unique Features": [
                        "Extensive use of metals, minerals, and alchemical preparations",
                        "Strong focus on spiritual discipline and yogic practices",
                        "Granular nosology with 4,448 disease classifications",
                        "Balanced catalogue of 32 internal and 32 external medicines"
                    ]
                },
                {
                    "Specializations": [
                        "Varma Kalai (vital point therapy)",
                        "Metallurgy and medical alchemy",
                        "Integrative spiritual healing modalities"
                    ]
                }
            ]
        ),
        KnowledgeSection(
            identifier="unani",
            title="Unani Medicine",
            icon="UN",
            origin="Classical Greece, advanced in Persia and the Arab world",
            philosophy="Four humors theory guiding health and disease",
            highlights=[
                {
                    "Humoral System": [
                        "Blood (Dam)",
                        "Phlegm (Balgham)",
                        "Yellow bile (Safra)",
                        "Black bile (Sauda)"
                    ]
                },
                {
                    "Diagnostic Methods": [
                        "Nabz (pulse examination)",
                        "Baul (urine analysis)",
                        "Baraz (stool evaluation)"
                    ]
                },
                {
                    "Treatments": [
                        "Ilaj-bit-Tadbeer (regimental therapies)",
                        "Ilaj-bit-Ghiza (diet-based interventions)",
                        "Ilaj-bit-Dawa (pharmacotherapy)",
                        "Ilaj-bit-Yad (surgical techniques)"
                    ]
                }
            ]
        ),
        KnowledgeSection(
            identifier="yoga",
            title="Yoga Therapy",
            icon="YG",
            origin="Ancient India",
            philosophy="Union of body, mind, and spirit for preventive and therapeutic care",
            highlights=[
                {
                    "Therapeutic Elements": [
                        "Asana sequences delivering physical conditioning",
                        "Pranayama for respiratory and autonomic regulation",
                        "Dhyana (meditation) for mental health",
                        "Kriyas (cleansing practices) for detoxification",
                        "Mudras and Bandhas for energetic modulation"
                    ]
                },
                {
                    "Health Approach": [
                        "Preventive healthcare and resilience building",
                        "Stress management and mental well-being",
                        "Chronic disease co-management",
                        "Rehabilitative support across conditions"
                    ]
                }
            ]
        )
    ],
    "other_systems": [
        {
            "title": "Naturopathy",
            "summary": "Global nature-cure tradition emphasising non-invasive therapies.",
            "principles": [
                "Healing power of nature",
                "Identify and treat the root cause",
                "First, do no harm",
                "Doctor as teacher",
                "Treat the whole person",
                "Prevention first"
            ],
            "therapies": [
                "Hydrotherapy",
                "Mud therapy",
                "Massage and bodywork",
                "Fasting therapy",
                "Acupressure"
            ]
        },
        {
            "title": "Sowa-Rigpa (Tibetan Medicine)",
            "summary": "Himalayan medical system integrating herbal, behavioral, and spiritual care.",
            "humors": [
                "Lung (Wind) - mental and nervous regulation",
                "Tripa (Bile) - metabolic heat",
                "Beken (Phlegm) - structural stability"
            ],
            "therapies": [
                "Herbal compound prescriptions",
                "Dietary and behavioral modulation",
                "External therapies",
                "Spiritual practices"
            ]
        }
    ],
    "comparative_analysis": {
        "headers": ["System", "Origin", "Core Elements", "Diagnostic Strength", "Treatment Focus"],
        "rows": [
            ["Ayurveda", "India", "Three Doshas", "Eight-fold exam, pulse analysis", "Herbal medicine, Panchakarma"],
            ["Siddha", "Tamil Nadu", "Three Humors", "Pulse, urine analytics", "Metals, minerals, alchemical medicine"],
            ["Unani", "Greece / Arab", "Four Humors", "Pulse, urine, stool", "Diet, regimental therapies"],
            ["Yoga", "India", "Subtle energy systems", "Observation, pulse awareness", "Asana, pranayama, meditation"],
            ["Naturopathy", "Global", "Natural healing tenets", "Holistic clinical evaluation", "Nature-based therapies"]
        ]
    },
    "taxonomy": {
        "disease_classification": {
            "Ayurveda": [
                "Vataja, Pittaja, Kaphaja, Sannipataja disorders",
                "Nija (endogenous) and Agantuja (exogenous) etiologies"
            ],
            "Siddha": [
                "Comprehensive catalogue of 4,448 disease types",
                "Humor imbalance as core classifier",
                "System-oriented categorisation"
            ],
            "Unani": [
                "Mizaj (temperament) driven schema",
                "Simple versus compound diseases",
                "Local versus systemic differentiation"
            ]
        },
        "diagnostic_parameters": {
            "Common": [
                "Pulse examination (Nadi / Nabz)",
                "Urine evaluation (Mutra / Baul)",
                "Tongue inspection",
                "Physical examination and patient history"
            ],
            "System Specific": [
                "Ayurveda: Prakriti profiling",
                "Siddha: Enn vagai thervu (eight diagnostic pillars)",
                "Unani: Mizaj assessment"
            ]
        },
        "treatment_modalities": {
            "Herbal Medicine": [
                "Ayurveda: complex multi-ingredient formulas",
                "Siddha: botanical, mineral, and metallic preparations",
                "Unani: single and compound drug regimens",
                "All systems reinforce diet and lifestyle adjustments"
            ],
            "Procedural Therapies": [
                "Ayurveda: Panchakarma detoxification",
                "Siddha: Varma therapy",
                "Unani: Ilaj-bit-Tadbeer regimens",
                "Yoga: Kriyas and structured asana therapy"
            ]
        }
    },
    "mapping_challenges": {
        "conceptual_differences": [
            "Holistic (TRADMED) versus reductionist (ICD-11) orientation",
            "Energy and humor-based diagnostics versus pathology-based taxonomy",
            "Preventive emphasis compared to ICD-11's diagnostic focus"
        ],
        "mapping_strategies": {
            "Direct": "Exact symptom or disease matches",
            "Symptomatic": "Pattern recognition across symptom clusters",
            "Functional": "System or organ function correlations",
            "Constitutional": "Patient constitution alignment"
        }
    },
    "fhir_integration": {
        "resources": [
            "CodeSystem for TRADMED terminology",
            "ValueSet collections for system-specific disease classes",
            "ConceptMap linking TRADMED entities to ICD-11",
            "Observation resources capturing traditional diagnostics",
            "Procedure definitions for traditional treatments",
            "Condition records for TRADMED entities"
        ]
    }
}


def get_tradmed_systems() -> List[KnowledgeSection]:
    return KNOWLEDGE_DATA["systems"]  # type: ignore[return-value]


def get_other_tradmed_systems() -> List[Dict[str, List[str]]]:
    return KNOWLEDGE_DATA["other_systems"]  # type: ignore[return-value]


def get_comparative_analysis() -> Dict[str, List[List[str]]]:
    return KNOWLEDGE_DATA["comparative_analysis"]  # type: ignore[return-value]


def get_taxonomy_overview() -> Dict[str, Dict[str, List[str]]]:
    return KNOWLEDGE_DATA["taxonomy"]  # type: ignore[return-value]


def get_mapping_challenges() -> Dict[str, object]:
    return KNOWLEDGE_DATA["mapping_challenges"]  # type: ignore[return-value]


def get_fhir_integration_notes() -> Dict[str, List[str]]:
    return KNOWLEDGE_DATA["fhir_integration"]  # type: ignore[return-value]


def get_knowledge_context() -> str:
    """Return a compact markdown summary for AI prompting."""
    lines: List[str] = []
    for section in get_tradmed_systems():
        lines.append(f"**{section.title}**")
        lines.append(f"Origin: {section.origin}")
        lines.append(f"Philosophy: {section.philosophy}")
        for highlight in section.highlights:
            for heading, items in highlight.items():
                joined = '; '.join(items)
                lines.append(f"{heading}: {joined}")
        lines.append("")
    challenges = get_mapping_challenges()
    lines.append("**Mapping Considerations**")
    for diff in challenges["conceptual_differences"]:
        lines.append(f"- {diff}")
    strategy = challenges["mapping_strategies"]
    lines.append("Strategies: " + ", ".join(f"{key} = {value}" for key, value in strategy.items()))
    lines.append("")
    fhir = get_fhir_integration_notes()
    lines.append("**FHIR Resources**: " + ", ".join(fhir["resources"]))
    return '\n'.join(lines)