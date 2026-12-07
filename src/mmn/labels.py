"""Criteria metadata, labels and standing disclosures used by the recommendation engine (and later the API/UI)."""
TYPICAL_ESTIMATE_LABEL = "Typical Property Estimate"   # mandatory label for any context-only model output

# direction: "benefit" = larger is better, "cost" = smaller is better.
CRITERIA = {
    "Su":  dict(label="Ultimate tensile strength", unit="MPa", direction="benefit", derived=False),
    "Sy":  dict(label="Yield strength", unit="MPa", direction="benefit", derived=False),
    "Ro":  dict(label="Density", unit="kg/m³", direction="cost", derived=False),
    "E":   dict(label="Young's modulus", unit="MPa", direction="benefit", derived=False),
    "A5":  dict(label="Elongation (ductility)", unit="%", direction="benefit", derived=False),
    "Bhn": dict(label="Brinell hardness", unit="HB", direction="benefit", derived=False),
    "HV":  dict(label="Vickers hardness", unit="HV", direction="benefit", derived=False),
    "Su_per_Ro": dict(label="Specific tensile strength (Su/density)", unit="kN·m/kg", direction="benefit", derived=True),
    "Sy_per_Ro": dict(label="Specific yield strength (Sy/density)", unit="kN·m/kg", direction="benefit", derived=True),
}
PROPERTY_ORDER = list(CRITERIA)

DATA_DISCLOSURES = [
    "The dataset does not establish whether Su and Sy are minimum-specified or typical values. Treat them as handbook values of unknown type and confirm against the governing standard or supplier certificate before design use.",
    "Units are provisional (MPa, kg/m³, %, HB, HV): consistent with the data but not stated in the source.",
    "Only dataset values are used. No predicted/estimated property is mixed into scoring. Missing properties are never filled with zero or a guess.",
    "Brinell (HB) and Vickers (HV) values are kept separate and never converted: the dataset does not support a reliable conversion.",
    "No cost, availability, manufacturability, corrosion, fatigue, thermal or sustainability data exist in the dataset, so none are scored.",
    "Material family and heat-treatment class are rule-based derivations by this project, not source columns.",
    "Rankings are a screening aid for the data supplied, not a certified material selection.",
]
