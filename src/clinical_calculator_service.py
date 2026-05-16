"""
Clinical Calculator Service — stateless clinical risk score calculators for CDS.

Supports: CHADS₂-VASc, HAS-BLED, CURB-65, Wells DVT, Wells PE,
          Child-Pugh, MELD, Framingham CVD, eGFR (CKD-EPI 2021), Body Metrics.

No database required — all computation is local arithmetic.
"""

import math
from typing import Any

from utils import log_info


class ClinicalCalculatorService:
    def __init__(self):
        pass

    async def initialize(self) -> None:
        log_info("ClinicalCalculatorService ready — 8 risk calculators loaded")

    # ── CHADS₂-VASc ───────────────────────────────────────────────────────────

    def chads_vasc(
        self,
        congestive_heart_failure: bool,
        hypertension: bool,
        age: int,
        diabetes: bool,
        stroke_tia_history: bool,
        vascular_disease: bool,
        sex_female: bool,
    ) -> dict[str, Any]:
        """CHA₂DS₂-VASc stroke risk score for atrial fibrillation (ESC 2020)."""
        score = 0
        breakdown: list[dict] = []

        if congestive_heart_failure:
            score += 1
            breakdown.append({"criterion": "C: Congestive heart failure", "points": 1})
        if hypertension:
            score += 1
            breakdown.append({"criterion": "H: Hypertension", "points": 1})
        if age >= 75:
            score += 2
            breakdown.append({"criterion": "A₂: Age ≥ 75", "points": 2})
        elif age >= 65:
            score += 1
            breakdown.append({"criterion": "A: Age 65–74", "points": 1})
        if diabetes:
            score += 1
            breakdown.append({"criterion": "D: Diabetes mellitus", "points": 1})
        if stroke_tia_history:
            score += 2
            breakdown.append({"criterion": "S₂: Stroke / TIA / thromboembolism history", "points": 2})
        if vascular_disease:
            score += 1
            breakdown.append({"criterion": "V: Vascular disease (MI, PAD, aortic plaque)", "points": 1})
        if sex_female:
            score += 1
            breakdown.append({"criterion": "Sc: Sex category female", "points": 1})

        # Annual stroke risk by score (Olesen et al. 2012)
        risk_table = {0: 0.0, 1: 1.3, 2: 2.2, 3: 3.2, 4: 4.0, 5: 6.7, 6: 9.8, 7: 9.6, 8: 6.7, 9: 15.2}
        annual_risk_pct = risk_table.get(min(score, 9), 15.2)

        non_sex_score = score - (1 if sex_female else 0)
        if non_sex_score == 0:
            anticoag = "not_recommended"
            recommendation = "No anticoagulation recommended"
        elif non_sex_score == 1:
            anticoag = "consider"
            recommendation = "Consider anticoagulation (clinical judgment required)"
        else:
            anticoag = "recommended"
            recommendation = "Oral anticoagulation recommended (unless contraindicated)"

        return {
            "score": score,
            "max_score": 9,
            "breakdown": breakdown,
            "annual_stroke_risk_percent": annual_risk_pct,
            "anticoagulation": anticoag,
            "recommendation": recommendation,
            "note": "Female sex alone (net score = 1) does not warrant OAC per ESC 2020 guidelines",
        }

    # ── HAS-BLED ──────────────────────────────────────────────────────────────

    def has_bled(
        self,
        uncontrolled_hypertension: bool,
        renal_dysfunction: bool,
        liver_dysfunction: bool,
        stroke_history: bool,
        prior_bleeding: bool,
        labile_inr: bool,
        age_over_65: bool,
        antiplatelet_nsaid_use: bool,
        alcohol_use: bool,
    ) -> dict[str, Any]:
        """HAS-BLED bleeding risk score for anticoagulated AF patients (ESC 2020)."""
        score = 0
        breakdown: list[dict] = []

        for flag, pts, label in [
            (uncontrolled_hypertension, 1, "H: Uncontrolled hypertension (SBP > 160 mmHg)"),
            (renal_dysfunction, 1, "A: Abnormal renal function (Cr > 200 µmol/L or dialysis)"),
            (liver_dysfunction, 1, "A: Abnormal liver function (cirrhosis / bilirubin > 2× ULN)"),
            (stroke_history, 1, "S: Stroke history"),
            (prior_bleeding, 1, "B: Bleeding history or predisposition"),
            (labile_inr, 1, "L: Labile INR (TTR < 60%)"),
            (age_over_65, 1, "E: Elderly (age > 65)"),
            (antiplatelet_nsaid_use, 1, "D: Antiplatelet / NSAID use"),
            (alcohol_use, 1, "D: Alcohol use (≥ 8 drinks/week)"),
        ]:
            if flag:
                score += pts
                breakdown.append({"criterion": label, "points": pts})

        if score == 0:
            risk_level, annual_risk_pct = "low", 0.9
        elif score == 1:
            risk_level, annual_risk_pct = "low", 3.4
        elif score == 2:
            risk_level, annual_risk_pct = "moderate", 4.1
        else:
            risk_level, annual_risk_pct = "high", 5.8

        return {
            "score": score,
            "max_score": 9,
            "breakdown": breakdown,
            "bleeding_risk": risk_level,
            "annual_major_bleeding_percent": annual_risk_pct,
            "recommendation": (
                "High risk: address modifiable factors; do not withhold anticoagulation solely based on HAS-BLED"
                if score >= 3
                else "Anticoagulation benefit likely outweighs bleeding risk; address modifiable factors"
            ),
        }

    # ── CURB-65 ───────────────────────────────────────────────────────────────

    def curb65(
        self,
        confusion: bool,
        urea_mmol_l: float | None = None,
        bun_mg_dl: float | None = None,
        respiratory_rate: int | None = None,
        systolic_bp: int | None = None,
        diastolic_bp: int | None = None,
        age: int | None = None,
    ) -> dict[str, Any]:
        """CURB-65 pneumonia severity score (BTS 2009)."""
        score = 0
        breakdown: list[dict] = []

        if confusion:
            score += 1
            breakdown.append({"criterion": "C: New-onset confusion", "points": 1})

        urea_high = False
        if urea_mmol_l is not None:
            urea_high = urea_mmol_l > 7.0
        elif bun_mg_dl is not None:
            urea_high = bun_mg_dl > 19.0
        if urea_high:
            score += 1
            breakdown.append({"criterion": "U: Urea > 7 mmol/L (BUN > 19 mg/dL)", "points": 1})

        if respiratory_rate is not None and respiratory_rate >= 30:
            score += 1
            breakdown.append({"criterion": "R: Respiratory rate ≥ 30/min", "points": 1})

        bp_low = (systolic_bp is not None and systolic_bp < 90) or (diastolic_bp is not None and diastolic_bp <= 60)
        if bp_low:
            score += 1
            breakdown.append({"criterion": "B: SBP < 90 mmHg or DBP ≤ 60 mmHg", "points": 1})

        if age is not None and age >= 65:
            score += 1
            breakdown.append({"criterion": "65: Age ≥ 65", "points": 1})

        if score <= 1:
            severity, mortality, recommendation = "low", "<1%", "Outpatient treatment appropriate"
        elif score == 2:
            severity, mortality, recommendation = "moderate", "~9%", "Consider short-stay hospitalization"
        else:
            severity = "high"
            mortality = "~22%"
            recommendation = "Hospitalization required" + ("; consider ICU admission" if score >= 4 else "")

        return {
            "score": score,
            "max_score": 5,
            "breakdown": breakdown,
            "severity": severity,
            "estimated_30day_mortality": mortality,
            "recommendation": recommendation,
        }

    # ── Wells DVT ─────────────────────────────────────────────────────────────

    def wells_dvt(
        self,
        active_cancer: bool,
        paralysis_or_immobilization: bool,
        bedridden_or_recent_surgery: bool,
        localized_tenderness: bool,
        entire_leg_swollen: bool,
        calf_swelling_3cm: bool,
        pitting_edema: bool,
        collateral_veins: bool,
        prior_dvt: bool,
        alternative_diagnosis_equally_likely: bool,
    ) -> dict[str, Any]:
        """Wells DVT pretest probability score."""
        score = 0
        breakdown: list[dict] = []

        for flag, pts, label in [
            (active_cancer, 1, "Active cancer (treatment or palliation within 6 months)"),
            (paralysis_or_immobilization, 1, "Paralysis, paresis, or recent plaster immobilization"),
            (bedridden_or_recent_surgery, 1, "Bedridden > 3 days or major surgery within 12 weeks"),
            (localized_tenderness, 1, "Localized tenderness along the deep venous system"),
            (entire_leg_swollen, 1, "Entire leg swollen"),
            (calf_swelling_3cm, 1, "Calf swelling > 3 cm compared to asymptomatic leg"),
            (pitting_edema, 1, "Pitting edema (greater in symptomatic leg)"),
            (collateral_veins, 1, "Collateral superficial veins (non-varicose)"),
            (prior_dvt, 1, "Previously documented DVT"),
        ]:
            if flag:
                score += pts
                breakdown.append({"criterion": label, "points": pts})

        if alternative_diagnosis_equally_likely:
            score -= 2
            breakdown.append({"criterion": "Alternative diagnosis at least as likely as DVT", "points": -2})

        if score <= 1:
            probability, prevalence = "low", "~5%"
            recommendation = "D-dimer recommended; if negative, DVT excluded"
        elif score == 2:
            probability, prevalence = "moderate", "~17%"
            recommendation = "Compression ultrasound recommended"
        else:
            probability, prevalence = "high", "~53%"
            recommendation = "Compression ultrasound; if negative, repeat in 1 week or venography"

        return {
            "score": score,
            "breakdown": breakdown,
            "pretest_probability": probability,
            "dvt_prevalence": prevalence,
            "recommendation": recommendation,
        }

    # ── Wells PE ──────────────────────────────────────────────────────────────

    def wells_pe(
        self,
        clinical_signs_of_dvt: bool,
        alternative_dx_less_likely: bool,
        heart_rate_over_100: bool,
        immobilization_or_surgery: bool,
        prior_dvt_or_pe: bool,
        hemoptysis: bool,
        malignancy: bool,
    ) -> dict[str, Any]:
        """Wells PE pretest probability score."""
        score = 0.0
        breakdown: list[dict] = []

        for flag, pts, label in [
            (clinical_signs_of_dvt, 3.0, "Clinical signs/symptoms of DVT"),
            (alternative_dx_less_likely, 3.0, "PE is #1 diagnosis or equally likely"),
            (heart_rate_over_100, 1.5, "Heart rate > 100 bpm"),
            (immobilization_or_surgery, 1.5, "Immobilization ≥ 3 days or surgery in past 4 weeks"),
            (prior_dvt_or_pe, 1.5, "Prior DVT or PE"),
            (hemoptysis, 1.0, "Hemoptysis"),
            (malignancy, 1.0, "Malignancy (active or treated within 6 months)"),
        ]:
            if flag:
                score += pts
                breakdown.append({"criterion": label, "points": pts})

        if score <= 4.0:
            probability, prevalence = "low", "~12%"
            recommendation = "D-dimer; if negative, PE excluded"
        elif score <= 6.0:
            probability, prevalence = "moderate", "~30%"
            recommendation = "CT pulmonary angiography (CTPA) recommended"
        else:
            probability, prevalence = "high", "~66%"
            recommendation = "CTPA required; consider empiric anticoagulation while awaiting imaging"

        return {
            "score": score,
            "breakdown": breakdown,
            "pretest_probability": probability,
            "pe_prevalence": prevalence,
            "recommendation": recommendation,
        }

    # ── Child-Pugh ────────────────────────────────────────────────────────────

    def child_pugh(
        self,
        encephalopathy_grade: int,
        ascites: str,
        bilirubin_mg_dl: float,
        albumin_g_dl: float,
        inr: float | None = None,
        pt_prolongation_sec: float | None = None,
    ) -> dict[str, Any]:
        """Child-Pugh score for hepatic cirrhosis severity.

        Args:
            encephalopathy_grade: 0 = none, 1–2 = grade 1-2, 3–4 = grade 3-4.
            ascites: "none" | "mild" | "moderate_severe".
            bilirubin_mg_dl: Total bilirubin in mg/dL.
            albumin_g_dl: Serum albumin in g/dL.
            inr: INR (preferred over PT prolongation).
            pt_prolongation_sec: PT prolongation in seconds (used if INR not provided).
        """
        score = 0
        breakdown: list[dict] = []

        enc_pts = 1 if encephalopathy_grade == 0 else (2 if encephalopathy_grade <= 2 else 3)
        score += enc_pts
        breakdown.append({"criterion": f"Encephalopathy grade {encephalopathy_grade}", "points": enc_pts})

        asc_pts = {"none": 1, "mild": 2, "moderate_severe": 3}.get(ascites, 2)
        score += asc_pts
        breakdown.append({"criterion": f"Ascites: {ascites}", "points": asc_pts})

        bil_pts = 1 if bilirubin_mg_dl < 2 else (2 if bilirubin_mg_dl <= 3 else 3)
        score += bil_pts
        breakdown.append({"criterion": f"Bilirubin {bilirubin_mg_dl} mg/dL", "points": bil_pts})

        alb_pts = 1 if albumin_g_dl > 3.5 else (2 if albumin_g_dl >= 2.8 else 3)
        score += alb_pts
        breakdown.append({"criterion": f"Albumin {albumin_g_dl} g/dL", "points": alb_pts})

        if inr is not None:
            pt_pts = 1 if inr < 1.7 else (2 if inr <= 2.3 else 3)
            breakdown.append({"criterion": f"INR {inr}", "points": pt_pts})
        elif pt_prolongation_sec is not None:
            pt_pts = 1 if pt_prolongation_sec < 4 else (2 if pt_prolongation_sec <= 6 else 3)
            breakdown.append({"criterion": f"PT prolongation {pt_prolongation_sec}s", "points": pt_pts})
        else:
            pt_pts = 2
            breakdown.append({"criterion": "PT/INR not provided (assumed moderate)", "points": pt_pts})
        score += pt_pts

        if score <= 6:
            cls, survival_1yr, survival_2yr = "A", "100%", "85%"
            description = "Well-compensated cirrhosis"
        elif score <= 9:
            cls, survival_1yr, survival_2yr = "B", "80%", "57%"
            description = "Significant functional compromise"
        else:
            cls, survival_1yr, survival_2yr = "C", "45%", "35%"
            description = "Decompensated cirrhosis"

        return {
            "score": score,
            "class": cls,
            "breakdown": breakdown,
            "description": description,
            "1_year_survival": survival_1yr,
            "2_year_survival": survival_2yr,
        }

    # ── MELD ──────────────────────────────────────────────────────────────────

    def meld(
        self,
        creatinine_mg_dl: float,
        bilirubin_mg_dl: float,
        inr: float,
        sodium_meq_l: float | None = None,
    ) -> dict[str, Any]:
        """MELD / MELD-Na score for end-stage liver disease (UNOS formula)."""
        cr = min(max(creatinine_mg_dl, 1.0), 4.0)
        bil = max(bilirubin_mg_dl, 1.0)
        inr_v = max(inr, 1.0)
        meld = round(10 * (0.957 * math.log(cr) + 0.378 * math.log(bil) + 1.120 * math.log(inr_v)) + 6.43, 1)

        meld_na = None
        if sodium_meq_l is not None:
            na = max(min(sodium_meq_l, 137.0), 125.0)
            meld_na = round(meld - na - (0.025 * meld * (140 - na)) + 140, 1)

        if meld < 10:
            mortality_90d = "<5%"
        elif meld < 20:
            mortality_90d = "10–20%"
        elif meld < 30:
            mortality_90d = "25–40%"
        elif meld < 40:
            mortality_90d = "50–70%"
        else:
            mortality_90d = ">70%"

        return {
            "meld_score": meld,
            "meld_na_score": meld_na,
            "inputs": {
                "creatinine_mg_dl": creatinine_mg_dl,
                "bilirubin_mg_dl": bilirubin_mg_dl,
                "inr": inr,
                "sodium_meq_l": sodium_meq_l,
            },
            "estimated_90day_mortality": mortality_90d,
            "note": "Creatinine is capped at 4.0 mg/dL; dialysis patients should use 4.0",
        }

    # ── Framingham 10-year CVD Risk ───────────────────────────────────────────

    def framingham_cvd(
        self,
        age: int,
        sex: str,
        total_cholesterol_mg_dl: float,
        hdl_cholesterol_mg_dl: float,
        systolic_bp: int,
        bp_treated: bool,
        smoker: bool,
        diabetic: bool,
    ) -> dict[str, Any]:
        """Framingham 10-year CVD risk score (Wilson et al. 2008 point system)."""
        is_male = sex.lower() in ("male", "m")

        if is_male:
            age_pts = {(0, 35): -9, (35, 40): -4, (40, 45): 0, (45, 50): 3, (50, 55): 6, (55, 60): 8, (60, 65): 10, (65, 70): 11, (70, 75): 12}.get(
                next((k for k in [(0, 35), (35, 40), (40, 45), (45, 50), (50, 55), (55, 60), (60, 65), (65, 70), (70, 75)] if k[0] <= age < k[1]), None), 13
            )
            tc_pts = 0 if total_cholesterol_mg_dl < 160 else (4 if total_cholesterol_mg_dl < 200 else (7 if total_cholesterol_mg_dl < 240 else (9 if total_cholesterol_mg_dl < 280 else 11)))
            hdl_pts = -1 if hdl_cholesterol_mg_dl >= 60 else (0 if hdl_cholesterol_mg_dl >= 50 else (1 if hdl_cholesterol_mg_dl >= 40 else 2))
            sbp_pts = (0 if systolic_bp < 120 else (2 if not bp_treated else 2) if systolic_bp < 130 else (1 if not bp_treated else 2) if systolic_bp < 160 else (2 if not bp_treated else 3))
            smoker_pts, diabetic_pts = (4 if smoker else 0), (3 if diabetic else 0)
            total_pts = age_pts + tc_pts + hdl_pts + sbp_pts + smoker_pts + diabetic_pts
            risk_table = {-3: 1, -2: 1, -1: 2, 0: 3, 1: 4, 2: 4, 3: 6, 4: 7, 5: 9, 6: 11, 7: 14, 8: 18, 9: 22, 10: 27, 11: 33, 12: 40}
            risk_pct = risk_table.get(max(-3, min(total_pts, 12)), 40 if total_pts > 12 else 1)
            optimal_risk = 5
        else:
            age_pts = {(0, 35): -7, (35, 40): -3, (40, 45): 0, (45, 50): 3, (50, 55): 6, (55, 60): 8, (60, 65): 10, (65, 70): 12, (70, 75): 14}.get(
                next((k for k in [(0, 35), (35, 40), (40, 45), (45, 50), (50, 55), (55, 60), (60, 65), (65, 70), (70, 75)] if k[0] <= age < k[1]), None), 16
            )
            tc_pts = 0 if total_cholesterol_mg_dl < 160 else (3 if total_cholesterol_mg_dl < 200 else (6 if total_cholesterol_mg_dl < 240 else (8 if total_cholesterol_mg_dl < 280 else 10)))
            hdl_pts = -1 if hdl_cholesterol_mg_dl >= 60 else (0 if hdl_cholesterol_mg_dl >= 50 else (1 if hdl_cholesterol_mg_dl >= 40 else 2))
            sbp_pts = (0 if systolic_bp < 120 else (1 if not bp_treated else 3) if systolic_bp < 130 else (2 if not bp_treated else 4) if systolic_bp < 140 else (3 if not bp_treated else 5) if systolic_bp < 160 else (4 if not bp_treated else 6))
            smoker_pts, diabetic_pts = (3 if smoker else 0), (4 if diabetic else 0)
            total_pts = age_pts + tc_pts + hdl_pts + sbp_pts + smoker_pts + diabetic_pts
            risk_table = {-2: 1, -1: 2, 0: 3, 1: 4, 2: 5, 3: 6, 4: 7, 5: 8, 6: 10, 7: 11, 8: 14, 9: 17, 10: 22, 11: 27, 12: 33, 13: 40}
            risk_pct = risk_table.get(max(-2, min(total_pts, 13)), 40 if total_pts > 13 else 1)
            optimal_risk = 3

        risk_category = "low" if risk_pct < 10 else ("intermediate" if risk_pct < 20 else "high")

        return {
            "total_points": total_pts,
            "10_year_cvd_risk_percent": risk_pct,
            "risk_category": risk_category,
            "age_matched_optimal_risk_percent": optimal_risk,
            "recommendation": (
                "High CVD risk: statin therapy + lifestyle modification strongly recommended"
                if risk_pct >= 20
                else "Lifestyle modification; consider statin if intermediate risk with risk-enhancing factors"
                if risk_pct >= 10
                else "Lifestyle optimization recommended"
            ),
            "note": "Framingham 2008 point system. Consider Taiwan/Asian-specific risk factors and thresholds.",
        }

    # ── eGFR (CKD-EPI 2021 race-free) ────────────────────────────────────────

    def egfr_ckd_epi(
        self,
        serum_creatinine_mg_dl: float,
        age: int,
        sex: str,
        serum_creatinine_umol_l: float | None = None,
    ) -> dict[str, Any]:
        """eGFR by CKD-EPI 2021 (race-free, creatinine-based) with CKD staging."""
        if serum_creatinine_umol_l is not None and serum_creatinine_mg_dl <= 0:
            scr = serum_creatinine_umol_l / 88.42
        else:
            scr = serum_creatinine_mg_dl

        is_female = sex.lower() in ("female", "f")
        kappa = 0.7 if is_female else 0.9
        alpha = -0.241 if is_female else -0.302
        sex_factor = 1.012 if is_female else 1.0

        ratio = scr / kappa
        egfr = round(142 * (min(ratio, 1) ** alpha) * (max(ratio, 1) ** -1.200) * (0.9938 ** age) * sex_factor, 1)

        if egfr >= 90:
            ckd_stage, ckd_desc = "G1", "Normal or high"
        elif egfr >= 60:
            ckd_stage, ckd_desc = "G2", "Mildly decreased"
        elif egfr >= 45:
            ckd_stage, ckd_desc = "G3a", "Mildly to moderately decreased"
        elif egfr >= 30:
            ckd_stage, ckd_desc = "G3b", "Moderately to severely decreased"
        elif egfr >= 15:
            ckd_stage, ckd_desc = "G4", "Severely decreased"
        else:
            ckd_stage, ckd_desc = "G5", "Kidney failure"

        dose_flags: list[str] = []
        if egfr < 30:
            dose_flags.append("Metformin: CONTRAINDICATED (avoid below eGFR 30)")
            dose_flags.append("NSAIDs: AVOID (high AKI risk)")
            dose_flags.append("Most renally cleared drugs need significant dose reduction")
        elif egfr < 45:
            dose_flags.append("Metformin: REDUCE dose (caution 30–45); monitor closely")
            dose_flags.append("NSAIDs: Use with caution; avoid prolonged use")
        if egfr < 45:
            dose_flags.append("SGLT2 inhibitors: glycaemic efficacy reduced; check drug-specific eGFR threshold")
        if egfr < 15:
            dose_flags.append("Nephrology referral: dialysis planning required")

        return {
            "egfr_ml_min_1_73m2": egfr,
            "ckd_stage": ckd_stage,
            "ckd_description": ckd_desc,
            "equation": "CKD-EPI 2021 (race-free, creatinine-based)",
            "inputs": {"serum_creatinine_mg_dl": round(scr, 3), "age": age, "sex": sex},
            "dose_adjustment_flags": dose_flags,
            "nephrology_referral_recommended": egfr < 30,
        }

    # ── Body Metrics ──────────────────────────────────────────────────────────

    def body_metrics(
        self,
        weight_kg: float,
        height_cm: float,
        age: int,
        sex: str,
        activity_level: str = "sedentary",
    ) -> dict[str, Any]:
        """BMI, IBW, ABW, BSA, and daily caloric requirements.

        Args:
            weight_kg: Actual body weight in kg.
            height_cm: Height in cm.
            age: Age in years.
            sex: "male" or "female".
            activity_level: sedentary | light | moderate | active | very_active.
        """
        height_m = height_cm / 100
        bmi = round(weight_kg / (height_m ** 2), 1)
        is_male = sex.lower() in ("male", "m")

        # Devine formula IBW (kg)
        height_above_5ft = max(0, height_cm / 2.54 - 60)
        ibw = round((50.0 if is_male else 45.5) + 2.3 * height_above_5ft, 1)
        ibw = max(ibw, 35.0)

        # Adjusted body weight (for obese patients: actual > 1.3× IBW)
        abw = round(ibw + 0.4 * (weight_kg - ibw), 1) if weight_kg > 1.3 * ibw else weight_kg

        # DuBois BSA (m²)
        bsa = round(0.007184 * (height_cm ** 0.725) * (weight_kg ** 0.425), 2)

        # BMI category — Taiwan/Asian standard (MOHW 2024)
        if bmi < 18.5:
            bmi_cat = "體重過輕 Underweight"
        elif bmi < 24.0:
            bmi_cat = "健康體重 Normal (Asian: 18.5–23.9)"
        elif bmi < 27.0:
            bmi_cat = "過重 Overweight (Asian: 24–26.9)"
        elif bmi < 30.0:
            bmi_cat = "輕度肥胖 Obese class I (27–29.9)"
        else:
            bmi_cat = "中重度肥胖 Obese class II+ (≥30)"

        # Mifflin-St Jeor BMR
        bmr = round(10 * weight_kg + 6.25 * height_cm - 5 * age + (5 if is_male else -161))
        activity_factors = {"sedentary": 1.2, "light": 1.375, "moderate": 1.55, "active": 1.725, "very_active": 1.9}
        tdee = round(bmr * activity_factors.get(activity_level, 1.2))

        return {
            "bmi": bmi,
            "bmi_category": bmi_cat,
            "bmi_note": "Uses Taiwan MOHW / Asian standard thresholds",
            "ideal_body_weight_kg": ibw,
            "adjusted_body_weight_kg": abw,
            "body_surface_area_m2": bsa,
            "basal_metabolic_rate_kcal": bmr,
            "total_daily_energy_kcal": tdee,
            "activity_level": activity_level,
        }
