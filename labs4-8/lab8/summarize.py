"""Summarize local Trivy results without publishing container metadata or local paths."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys


def summarize(directory):
    reports = {}
    for name in ("web", "db", "dockerfile"):
        path = directory / f"{name}.json"
        if name == "dockerfile" and directory.name in {"before", "intermediate"}:
            continue
        data = path.read_bytes()
        report = json.loads(data)
        rows = report["Results"]
        result = {
            "trivy": report["Trivy"]["Version"],
            "created": report["CreatedAt"],
            "report_sha256": sha256(data).hexdigest(),
        }
        if name == "dockerfile":
            checks = {row["Target"]: row["MisconfSummary"] for row in rows if row["Type"] == "dockerfile"}
            if len(checks) != 2 or not all(item["Successes"] for item in checks.values()):
                raise RuntimeError("Expected checks for both Dockerfiles")
            result["checks"] = checks
            print("Dockerfile:", checks)
        else:
            metadata = report["Metadata"]
            result["image_id"] = metadata["ImageID"]
            result["os"] = metadata["OS"]
            findings = [v for row in rows for v in row.get("Vulnerabilities", [])]
            result["total"] = len(findings)
            result["identifiers"] = len({v["VulnerabilityID"] for v in findings})
            result["by_severity"] = Counter(v["Severity"] for v in findings)
            result["with_fixed_version"] = Counter(v["Severity"] for v in findings if v.get("FixedVersion"))
            result["priority"] = [
                {key: v.get(key) for key in ("VulnerabilityID", "PkgName", "Severity", "InstalledVersion", "FixedVersion")}
                for v in findings if v["Severity"] in ("HIGH", "CRITICAL")
            ]
            print(f"{name}: {len(findings)} records, {result['identifiers']} unique IDs, {dict(result['by_severity'])}")
        reports[name] = result
    (directory / "summary.json").write_text(json.dumps(reports, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    summarize(Path(sys.argv[1]))
