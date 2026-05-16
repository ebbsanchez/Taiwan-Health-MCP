"""
FHIR Observation Service — FHIR R4 Observation, DiagnosticReport, and Bundle generation.

Generates TWCore IG-compliant FHIR resources for Taiwan EMR integration.
Looks up LOINC metadata from the local database to enrich Observation resources.
"""

import json
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from uuid import uuid4

import asyncpg

from utils import log_error, log_info

# TWCore IG profile URLs (v1.0.0)
_TWCORE_OBS_PROFILE = "https://twcore.mohw.gov.tw/ig/twcore/StructureDefinition/Observation-laboratoryResult-twcore"
_TWCORE_DR_PROFILE = "https://twcore.mohw.gov.tw/ig/twcore/StructureDefinition/DiagnosticReport-twcore"

# Standard FHIR systems
_LOINC_SYSTEM = "http://loinc.org"
_OBS_CATEGORY_SYSTEM = "http://terminology.hl7.org/CodeSystem/observation-category"
_OBS_INTERP_SYSTEM = "http://terminology.hl7.org/CodeSystem/v3-ObservationInterpretation"
_UCUM_SYSTEM = "http://unitsofmeasure.org"

_INTERP_DISPLAY = {
    "N": "Normal", "H": "High", "L": "Low",
    "HH": "Critical High", "LL": "Critical Low",
    "A": "Abnormal", "AA": "Critical Abnormal",
}


def _taiwan_now() -> str:
    return datetime.now().strftime("%Y-%m-%dT%H:%M:%S+08:00")


class FHIRObservationService:
    def __init__(self, pool: asyncpg.Pool):
        self.pool = pool

    async def initialize(self) -> None:
        try:
            count = await self.pool.fetchval("SELECT COUNT(*) FROM loinc.concepts")
            log_info("FHIRObservationService ready", loinc_concepts=count)
        except Exception as e:
            log_error("FHIRObservationService: LOINC table unavailable", error=str(e))

    # ── LOINC lookup ──────────────────────────────────────────────────────────

    async def _get_loinc_info(self, loinc_code: str) -> Optional[Dict]:
        try:
            async with self.pool.acquire() as conn:
                row = await conn.fetchrow(
                    """SELECT loinc_num, long_common_name, component, property,
                              time_aspect, system AS specimen_system, scale_type,
                              unit, name_zh, common_name_zh
                       FROM loinc.concepts WHERE loinc_num = $1""",
                    loinc_code,
                )
            return dict(row) if row else None
        except Exception as e:
            log_error("LOINC lookup failed", loinc_code=loinc_code, error=str(e))
            return None

    # ── Observation ───────────────────────────────────────────────────────────

    async def create_observation(
        self,
        loinc_code: str,
        value: float | str,
        unit: str,
        patient_id: str,
        status: Literal["registered", "preliminary", "final", "amended", "corrected", "cancelled"] = "final",
        effective_datetime: Optional[str] = None,
        performer_id: Optional[str] = None,
        encounter_id: Optional[str] = None,
        interpretation: Optional[Literal["N", "H", "L", "HH", "LL", "A", "AA"]] = None,
        reference_range_low: Optional[float] = None,
        reference_range_high: Optional[float] = None,
        note: Optional[str] = None,
        use_twcore_profile: bool = True,
    ) -> Dict:
        """Generate a FHIR R4 Observation resource from a lab result.

        Looks up LOINC metadata from the local database to populate display names
        and Chinese text. Uses TWCore IG profile by default.
        """
        loinc_info = await self._get_loinc_info(loinc_code)
        now = _taiwan_now()
        obs_id = f"obs-{patient_id}-{loinc_code.replace('-', '')}-{uuid4().hex[:8]}"

        profiles = [_TWCORE_OBS_PROFILE] if use_twcore_profile else ["http://hl7.org/fhir/StructureDefinition/Observation"]

        loinc_display = (loinc_info or {}).get("long_common_name", loinc_code)
        loinc_text = (
            (loinc_info or {}).get("common_name_zh")
            or (loinc_info or {}).get("name_zh")
            or loinc_display
        )

        obs: Dict = {
            "resourceType": "Observation",
            "id": obs_id,
            "meta": {"profile": profiles, "lastUpdated": now},
            "status": status,
            "category": [{"coding": [{"system": _OBS_CATEGORY_SYSTEM, "code": "laboratory", "display": "Laboratory"}]}],
            "code": {
                "coding": [{"system": _LOINC_SYSTEM, "code": loinc_code, "display": loinc_display}],
                "text": loinc_text,
            },
            "subject": {"reference": f"Patient/{patient_id}"},
            "effectiveDateTime": effective_datetime or now,
            "issued": now,
        }

        if isinstance(value, (int, float)):
            obs["valueQuantity"] = {"value": float(value), "unit": unit, "system": _UCUM_SYSTEM, "code": unit}
        else:
            obs["valueString"] = str(value)

        if reference_range_low is not None or reference_range_high is not None:
            rr: Dict = {}
            if reference_range_low is not None:
                rr["low"] = {"value": reference_range_low, "unit": unit, "system": _UCUM_SYSTEM}
            if reference_range_high is not None:
                rr["high"] = {"value": reference_range_high, "unit": unit, "system": _UCUM_SYSTEM}
            obs["referenceRange"] = [rr]

        if interpretation:
            obs["interpretation"] = [{"coding": [{"system": _OBS_INTERP_SYSTEM, "code": interpretation, "display": _INTERP_DISPLAY.get(interpretation, interpretation)}]}]

        if encounter_id:
            obs["encounter"] = {"reference": f"Encounter/{encounter_id}"}
        if performer_id:
            obs["performer"] = [{"reference": f"Practitioner/{performer_id}"}]
        if note:
            obs["note"] = [{"text": note, "time": now}]

        if loinc_info:
            obs["_loinc_context"] = {
                "component": loinc_info.get("component"),
                "property": loinc_info.get("property"),
                "specimen_system": loinc_info.get("specimen_system"),
                "scale_type": loinc_info.get("scale_type"),
                "recommended_unit": loinc_info.get("unit"),
            }

        return obs

    # ── DiagnosticReport ──────────────────────────────────────────────────────

    async def create_diagnostic_report(
        self,
        observations: List[Dict],
        patient_id: str,
        report_title: str,
        status: Literal["registered", "partial", "preliminary", "final", "amended"] = "final",
        effective_datetime: Optional[str] = None,
        performer_id: Optional[str] = None,
        encounter_id: Optional[str] = None,
        conclusion: Optional[str] = None,
        use_twcore_profile: bool = True,
    ) -> Dict:
        """Generate a FHIR R4 DiagnosticReport from a panel of Observation resources."""
        now = _taiwan_now()
        report_id = f"report-{patient_id}-{uuid4().hex[:8]}"
        profiles = [_TWCORE_DR_PROFILE] if use_twcore_profile else ["http://hl7.org/fhir/StructureDefinition/DiagnosticReport"]

        report: Dict = {
            "resourceType": "DiagnosticReport",
            "id": report_id,
            "meta": {"profile": profiles, "lastUpdated": now},
            "status": status,
            "category": [{"coding": [{"system": _OBS_CATEGORY_SYSTEM, "code": "laboratory", "display": "Laboratory"}]}],
            "code": {
                "coding": [{"system": _LOINC_SYSTEM, "code": "11502-2", "display": "Laboratory report"}],
                "text": report_title,
            },
            "subject": {"reference": f"Patient/{patient_id}"},
            "effectiveDateTime": effective_datetime or now,
            "issued": now,
            "result": [{"reference": f"Observation/{obs['id']}"} for obs in observations if obs.get("id")],
        }

        if performer_id:
            report["performer"] = [{"reference": f"Practitioner/{performer_id}"}]
        if encounter_id:
            report["encounter"] = {"reference": f"Encounter/{encounter_id}"}
        if conclusion:
            report["conclusion"] = conclusion

        return report

    # ── Bundle ────────────────────────────────────────────────────────────────

    def build_bundle(
        self,
        resources: List[Dict],
        bundle_type: Literal["transaction", "collection", "document", "batch"] = "collection",
        patient_id: Optional[str] = None,
    ) -> Dict:
        """Assemble FHIR resources into a Bundle for EMR submission.

        For ``bundle_type="transaction"``, each entry gets a PUT request element
        suitable for atomic FHIR server writes.
        """
        now = _taiwan_now()
        bundle_id = f"bundle-{uuid4().hex[:8]}"

        entries: List[Dict] = []
        for resource in resources:
            if not isinstance(resource, dict):
                continue
            rt = resource.get("resourceType", "Resource")
            rid = resource.get("id", uuid4().hex[:8])
            entry: Dict = {"fullUrl": f"urn:uuid:{rid}", "resource": resource}
            if bundle_type == "transaction":
                entry["request"] = {"method": "PUT", "url": f"{rt}/{rid}"}
            elif bundle_type == "batch":
                entry["request"] = {"method": "POST", "url": rt}
            entries.append(entry)

        bundle: Dict = {
            "resourceType": "Bundle",
            "id": bundle_id,
            "meta": {"lastUpdated": now},
            "type": bundle_type,
            "timestamp": now,
            "total": len(entries),
            "entry": entries,
        }
        if patient_id:
            bundle["_patient_context"] = {"patient_id": patient_id}

        return bundle

    def validate_observation(self, obs: Dict) -> Dict:
        """Perform basic structural validation on a FHIR R4 Observation resource."""
        errors: List[str] = []
        warnings: List[str] = []

        for field in ("resourceType", "status", "code", "subject"):
            if field not in obs:
                errors.append(f"Missing required field: {field}")
        if obs.get("resourceType") != "Observation":
            errors.append("resourceType must be 'Observation'")
        if "valueQuantity" not in obs and "valueString" not in obs and "valueCodeableConcept" not in obs:
            warnings.append("No value element present; consider adding valueQuantity or valueString")
        if "effectiveDateTime" not in obs and "effectivePeriod" not in obs:
            warnings.append("No effectiveDateTime — time of observation is unknown")

        return {"valid": len(errors) == 0, "errors": errors, "warnings": warnings}

    def to_json_string(self, resource: Any, indent: int = 2) -> str:
        return json.dumps(resource, ensure_ascii=False, indent=indent)
