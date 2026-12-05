#!/usr/bin/env python3
"""Run shared JetBrains inspections and fail on reported warnings or errors."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    root = Path(__file__).resolve().parents[2]
    environment = os.environ.copy()
    dotnet_root = environment.get("DOTNET_ROOT")
    if dotnet_root and (Path(dotnet_root) / "dotnet").is_file():
        environment["PATH"] = dotnet_root + os.pathsep + environment.get("PATH", "")
    configuration = sys.argv[1] if len(sys.argv) > 1 else "Release"
    with tempfile.TemporaryDirectory(prefix="inspectcode-") as directory:
        report = Path(directory) / "report.sarif"
        command = [
            "dotnet", "tool", "run", "jb", "inspectcode", "dotnet-template.slnx",
            "--no-build", "--no-builtin-settings", "--settings=dotnet-template.slnx.DotSettings",
            "--severity=WARNING", f"--properties=Configuration={configuration}", "--no-updates",
            f"--output={report}",
        ]
        result = subprocess.run(command, cwd=root, env=environment, check=False)
        if result.returncode:
            return result.returncode
        try:
            document = json.loads(report.read_text(encoding="utf-8"))
            if document.get("version") != "2.1.0" or not document.get("runs"):
                raise ValueError("invalid SARIF report")
            findings = [item for run in document["runs"] for item in run["results"]]
        except (OSError, ValueError, KeyError, TypeError) as error:
            print(f"JetBrains inspection report could not be verified: {error}", file=sys.stderr)
            return 1
        for item in findings:
            physical = item["locations"][0]["physicalLocation"]
            path = physical["artifactLocation"]["uri"]
            line = physical["region"]["startLine"]
            print(f"{path}:{line}: {item['ruleId']}: {item['message']['text']}")
        if findings:
            print(f"JetBrains inspections reported {len(findings)} warning(s) or error(s).", file=sys.stderr)
            return 1
        print("JetBrains inspections passed with no warnings or errors.")
        return 0


if __name__ == "__main__":
    sys.exit(main())
