"""Config-driven clinical rules engine for lab report status classification.

All reference ranges, critical thresholds, and unit conversion factors are loaded
from YAML configuration files. No medical numbers are hardcoded in Python.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from src.rules.range_parser import ParsedRange, parse_printed_range


def _normalize_unit_key(unit: str) -> str:
    return unit.strip().lower().replace(" ", "")


class RulesEngine:
    """Evaluate extracted lab test items against printed and cited/fixture ranges."""

    def __init__(
        self,
        reference_cfg: dict[str, Any],
        rules_cfg: dict[str, Any],
        is_fixture: bool = False,
        conversions_cfg: dict[str, Any] | None = None,
    ) -> None:
        self.reference_cfg = reference_cfg
        self.rules_cfg = rules_cfg
        self.is_fixture = is_fixture
        self.confidence_threshold = float(rules_cfg.get("confidence_threshold", 0.85))
        self.critical_rule = str(rules_cfg.get("critical_rule", "union"))
        self.critical_sources = set(rules_cfg.get("critical_sources", []))

        if conversions_cfg is not None:
            self._conversions: list[dict[str, Any]] = list(conversions_cfg.get("unit_conversions", []))
        elif "unit_conversions_ref" in reference_cfg:
            conv_path = Path(str(reference_cfg["unit_conversions_ref"]))
            loaded = yaml.safe_load(conv_path.read_text(encoding="utf-8"))
            self._conversions = list(loaded.get("unit_conversions", []))
        else:
            self._conversions = list(reference_cfg.get("unit_conversions", []))
        self._critical_by_test: dict[str, list[dict[str, Any]]] = {}
        self._fallback_by_test: dict[str, list[dict[str, Any]]] = {}
        self._canonical_units: dict[str, str] = {}
        self._known_tests: set[str] = set()

        if is_fixture and "test_types" in reference_cfg:
            self._load_fixture_table(reference_cfg)
        else:
            self._load_clinical_table(reference_cfg)

    def _load_fixture_table(self, cfg: dict[str, Any]) -> None:
        for panel in cfg.get("test_types", {}).values():
            for param in panel.get("parameters", []):
                name = str(param["canonical_name"])
                self._known_tests.add(name)
                unit = str(param["canonical_unit"])
                self._canonical_units[name] = unit
                c_low = param.get("critical_low")
                c_high = param.get("critical_high")
                if c_low is not None or c_high is not None:
                    self._critical_by_test[name] = [
                        {
                            "canonical_unit": unit,
                            "source_id": "synthetic_fixture",
                            "population": {"age_min_years": 18, "age_max_years": 120, "sex": "any"},
                            "critical_low": {"value": float(c_low), "inclusive": False} if c_low is not None else None,
                            "critical_high": {"value": float(c_high), "inclusive": False} if c_high is not None else None,
                        }
                    ]
                self._fallback_by_test[name] = [
                    {
                        "canonical_unit": unit,
                        "normal_low": float(param["normal_low"]),
                        "normal_high": float(param["normal_high"]),
                        "source_id": "synthetic_fixture",
                        "population": {"age_min_years": 18, "age_max_years": 120, "sex": "any"},
                    }
                ]

    def _load_clinical_table(self, cfg: dict[str, Any]) -> None:
        for name, entries in cfg.get("critical_values", {}).items():
            self._known_tests.add(str(name))
            self._critical_by_test[str(name)] = list(entries)
            if entries:
                self._canonical_units[str(name)] = str(entries[0]["canonical_unit"])
        for name, entries in cfg.get("fallback_ranges", {}).items():
            self._known_tests.add(str(name))
            self._fallback_by_test[str(name)] = list(entries)
            if entries and str(name) not in self._canonical_units:
                self._canonical_units[str(name)] = str(entries[0]["canonical_unit"])

    def convert_unit(self, test_name: str, value: float, from_unit: str, to_unit: str) -> float | None:
        """Convert ``value`` from ``from_unit`` to ``to_unit`` using cited factors only."""
        fk = _normalize_unit_key(from_unit)
        tk = _normalize_unit_key(to_unit)
        if fk == tk:
            return value
        for conv in self._conversions:
            tests = conv.get("applicable_tests", [])
            if tests and test_name not in tests:
                continue
            cf = _normalize_unit_key(str(conv["from_unit"]))
            ct = _normalize_unit_key(str(conv["to_unit"]))
            factor = float(conv["factor"])
            if fk == cf and tk == ct:
                return value * factor
            if fk == ct and tk == cf and factor != 0.0:
                return value / factor
        return None

    def _population_matches(self, pop: dict[str, Any], age: int | None, sex: str | None) -> bool:
        pop_sex = str(pop.get("sex", "any")).lower()
        if pop_sex != "any":
            if not sex or sex.strip().lower() != pop_sex:
                return False
        if age is not None:
            if "age_min_years" in pop and age < int(pop["age_min_years"]):
                return False
            if "age_max_years" in pop and age > int(pop["age_max_years"]):
                return False
        return True

    def _check_critical(
        self,
        test_name: str,
        value: float,
        unit: str,
        age: int | None,
        sex: str | None,
    ) -> tuple[str | None, list[str], str | None]:
        """Return ``(critical_status, triggering_sources, error_reason)``."""
        entries = self._critical_by_test.get(test_name, [])
        if not entries:
            return None, [], None

        low_triggers: list[str] = []
        high_triggers: list[str] = []

        for entry in entries:
            src_id = str(entry.get("source_id", "unknown"))
            if not self.is_fixture and self.critical_sources and src_id not in self.critical_sources:
                continue
            if not self._population_matches(entry.get("population", {}), age, sex):
                continue
            target_unit = str(entry["canonical_unit"])
            converted = self.convert_unit(test_name, value, unit, target_unit)
            if converted is None:
                return None, [], "unit_mismatch_no_cited_factor"

            cl = entry.get("critical_low")
            if cl is not None:
                thresh = float(cl["value"])
                inc = bool(cl.get("inclusive", False))
                if (converted <= thresh) if inc else (converted < thresh):
                    low_triggers.append(src_id)

            ch = entry.get("critical_high")
            if ch is not None:
                thresh = float(ch["value"])
                inc = bool(ch.get("inclusive", False))
                if (converted >= thresh) if inc else (converted > thresh):
                    high_triggers.append(src_id)

        if low_triggers:
            return "critical_low", low_triggers, None
        if high_triggers:
            return "critical_high", high_triggers, None
        return None, [], None

    def _range_overlaps_plausible(self, test_name: str, parsed: ParsedRange, unit: str) -> bool:
        """Verify printed range is consistent with cited/fixture plausible bounds if present."""
        if parsed.low is not None and parsed.high is not None and parsed.low >= parsed.high:
            return False
        fb_entries = self._fallback_by_test.get(test_name, [])
        if not fb_entries:
            return True
        for fb in fb_entries:
            fb_low = fb.get("normal_low")
            fb_high = fb.get("normal_high")
            fb_unit = str(fb["canonical_unit"])
            p_low = self.convert_unit(test_name, parsed.low, unit, fb_unit) if parsed.low is not None else None
            p_high = self.convert_unit(test_name, parsed.high, unit, fb_unit) if parsed.high is not None else None
            if (parsed.low is not None and p_low is None) or (parsed.high is not None and p_high is None):
                continue
            lo_a = p_low if p_low is not None else float("-inf")
            hi_a = p_high if p_high is not None else float("inf")
            lo_b = float(fb_low) if fb_low is not None else float("-inf")
            hi_b = float(fb_high) if fb_high is not None else float("inf")
            if lo_a <= hi_b and lo_b <= hi_a:
                return True
        return False

    def _compare_to_range(self, value: float, parsed: ParsedRange) -> str:
        if parsed.low is not None:
            if (value < parsed.low) if parsed.low_inclusive else (value <= parsed.low):
                return "low"
        if parsed.high is not None:
            if (value > parsed.high) if parsed.high_inclusive else (value >= parsed.high):
                return "high"
        return "normal"

    def evaluate_test(
        self,
        item: dict[str, Any],
        age: int | None = None,
        sex: str | None = None,
    ) -> dict[str, Any]:
        """Classify one extracted test item according to Phase 3 decision order."""
        test_name = str(item.get("test_name_canonical") or "").strip()
        raw_val = item.get("value")
        unit = str(item.get("unit_canonical") or "").strip()
        printed_range = str(item.get("printed_reference_range") or "").strip()
        field_confs = item.get("field_confidences") or {}

        def _result(
            status: str,
            provenance: str,
            reason_code: str,
            triggering_sources: list[str] | None = None,
            possible_critical: bool = False,
        ) -> dict[str, Any]:
            return {
                "test_name_canonical": test_name,
                "value": raw_val,
                "unit_canonical": unit,
                "status": status,
                "provenance": provenance,
                "triggering_sources": triggering_sources or [],
                "reason_code": reason_code,
                "possible_critical": possible_critical,
            }

        if age is not None and age < 18:
            return _result("needs_verification", "none", "pediatric_not_supported")

        if raw_val is None:
            return _result("needs_verification", "none", "missing_value")

        value = float(raw_val)

        if not test_name:
            return _result("needs_verification", "none", "failed_extraction")

        # Abstention gate for Phase 2 low confidence / needs_verification
        name_conf = float(field_confs.get("test_name", item.get("confidence", 1.0)))
        val_conf = float(field_confs.get("value", item.get("confidence", 1.0)))
        low_conf = (
            bool(item.get("needs_verification", False))
            or name_conf < self.confidence_threshold
            or val_conf < self.confidence_threshold
        )
        if low_conf:
            crit_status, crit_srcs, _ = (
                self._check_critical(test_name, value, unit, age, sex) if unit else (None, [], None)
            )
            return _result(
                "needs_verification",
                "none",
                "low_ocr_confidence",
                possible_critical=(crit_status is not None),
            )

        if not unit:
            return _result("needs_verification", "none", "unit_mismatch_no_cited_factor")

        # Step 3: Critical value check
        crit_status, crit_srcs, crit_err = self._check_critical(test_name, value, unit, age, sex)
        if crit_err is not None:
            return _result("needs_verification", "none", crit_err)
        if crit_status is not None:
            reason = "below_cited_critical_low" if crit_status == "critical_low" else "above_cited_critical_high"
            return _result(
                crit_status,
                ",".join(crit_srcs),
                reason,
                triggering_sources=crit_srcs,
                possible_critical=True,
            )

        # Step 4: Printed reference range (used first)
        if printed_range:
            parsed = parse_printed_range(printed_range)
            if parsed is None:
                return _result("needs_verification", "printed_range", "unparseable_or_qualitative_range")
            range_unit = parsed.unit or str(item.get("printed_range_unit") or item.get("printed_unit") or unit)
            target_unit = self._canonical_units.get(test_name, unit)
            conv_val = self.convert_unit(test_name, value, unit, target_unit)
            conv_low = self.convert_unit(test_name, parsed.low, range_unit, target_unit) if parsed.low is not None else None
            conv_high = self.convert_unit(test_name, parsed.high, range_unit, target_unit) if parsed.high is not None else None
            if (
                conv_val is None
                or (parsed.low is not None and conv_low is None)
                or (parsed.high is not None and conv_high is None)
            ):
                return _result("needs_verification", "printed_range", "unit_mismatch_no_cited_factor")
            conv_parsed = ParsedRange(
                low=conv_low,
                high=conv_high,
                low_inclusive=parsed.low_inclusive,
                high_inclusive=parsed.high_inclusive,
                unit=target_unit,
            )
            if not self._range_overlaps_plausible(test_name, conv_parsed, target_unit):
                return _result("needs_verification", "printed_range", "range_inconsistent")
            status = self._compare_to_range(conv_val, conv_parsed)
            return _result(status, "printed_range", f"printed_range_{status}")

        # Step 5: Cited fallback range (only when no printed range exists)
        if age is None or not sex:
            return _result("needs_verification", "none", "missing_age_or_sex_for_fallback")

        fb_entries = self._fallback_by_test.get(test_name, [])
        matched_fb = next(
            (fb for fb in fb_entries if self._population_matches(fb.get("population", {}), age, sex)),
            None,
        )
        if matched_fb is None:
            return _result("needs_verification", "none", "missing_cited_fallback_range")

        fb_unit = str(matched_fb["canonical_unit"])
        converted = self.convert_unit(test_name, value, unit, fb_unit)
        if converted is None:
            return _result("needs_verification", str(matched_fb["source_id"]), "unit_mismatch_no_cited_factor")

        fb_parsed = ParsedRange(
            low=float(matched_fb["normal_low"]) if matched_fb.get("normal_low") is not None else None,
            high=float(matched_fb["normal_high"]) if matched_fb.get("normal_high") is not None else None,
            low_inclusive=not bool(matched_fb.get("low_exclusive", False)),
            high_inclusive=not bool(matched_fb.get("high_exclusive", False)),
            unit=fb_unit,
        )
        status = self._compare_to_range(converted, fb_parsed)
        return _result(status, str(matched_fb["source_id"]), f"cited_fallback_{status}")
