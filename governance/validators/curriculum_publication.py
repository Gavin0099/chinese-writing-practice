"""D-04 path-only advisory; it cannot establish content or deployment safety."""

import posixpath

from governance_tools.validator_interface import DomainValidator, ValidatorResult


class CurriculumPublicationValidator(DomainValidator):
    @property
    def rule_ids(self):
        return ["common"]

    def validate(self, payload):
        paths = payload.get("changed_files")
        if not isinstance(paths, list) or any(not isinstance(path, str) for path in paths):
            return ValidatorResult(False, self.rule_ids, violations=["Expected a list of paths."],
                                   evidence_summary="Path input unavailable.")
        violations = []
        for path in paths:
            normalized = posixpath.normpath(path.replace("\\", "/")).casefold()
            parts = normalized.split("/")
            private = parts[:3] == ["artifacts", "runtime", "curriculum-115"]
            workbook = parts[-1] == "sinica-20260723.xlsx"
            if private or workbook:
                violations.append(f"D-04 restricted path: {path!r}")
        return ValidatorResult(
            ok=not violations, rule_ids=self.rule_ids, violations=violations,
            evidence_summary=f"Checked {len(paths)} paths against the documented private directory and source workbook; content and deployment not checked.",
        )
