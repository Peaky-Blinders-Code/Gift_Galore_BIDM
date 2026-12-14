
from pathlib import Path
import csv
import hashlib

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "FILE_MANIFEST.csv"
MARKDOWN_AUDIT = ROOT / "MARKDOWN_AUDIT.csv"


def sha256_file(path):
    digest = hashlib.sha256()

    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def classify_file(relative_path):
    parts = relative_path.parts
    path = relative_path.as_posix()

    if ".venv" in parts or "venv" in parts:
        return "Python virtual environment; retained as requested; machine-specific"

    if path.startswith("Stage5_Data_Mining/01_RFM_Clustering/"):
        return "Stage 5 RFM Clustering implementation, outputs, and evidence"

    if path.startswith("Stage5_Data_Mining/02_Nonreturn_Classification/"):
        return "Stage 5 Non-return Classification workstream; teammate-owned"

    if path.startswith("Stage5_Data_Mining/03_Association_Rules/"):
        return "Stage 5 Association Rule Mining implementation, outputs, and evidence"

    if path.startswith("Stage5_Data_Mining/"):
        return "Stage 5 supporting data, configuration, and documentation"

    if path.startswith("stage1/"):
        return "Stage 1 business problem and context; approval status pending"

    if path.startswith("Stage2_ETL_&Warehouse/"):
        return "Stage 2 Data Warehouse and ETL source, database, and outputs"

    if path.startswith("stage3_olap_output/"):
        return "Stage 3 OLAP queries, outputs, reports, and evidence"

    if path.startswith("stage4_python_analytics/"):
        return "Stage 4 Python analysis, datasets, validation, and Stage 5 handoff"

    if path.startswith("docs/"):
        return "Project documentation and change history"

    if path.startswith("reference/"):
        return "Reference material and project requirements"

    if path.startswith("online+retail/"):
        return "Supplied source dataset"

    if path in {
        "README_HANDOFF.md",
        "MARKDOWN_AUDIT.csv",
        "Stage 2 Summary & Team Handoff Guide.pdf",
    }:
        return "Project handoff documentation"

    return "Other included project file"


def audit_markdown():
    rows = []

    descriptions = {
        "README_HANDOFF.md": (
            "Active Stage 1–5 working handoff",
            "Updated to reflect RFM and Association workstreams; "
            "Non-return Classification and integrated Stage 5 report remain pending."
        ),
        "docs/Phase3_Change_Record.md": (
            "Active change history",
            "Retained as historical change record; not rewritten."
        ),
        "docs/Stage_01_Business_Problem_and_Context.md": (
            "Current Stage 1 v3.1 candidate",
            "Stage 1 formal approval remains pending."
        ),
        "docs/Stage_04_Analytical_Design_and_Data_Contract.md": (
            "Stage 4 analytical design and data contract",
            "Retained; consult its stated implementation and approval caveats."
        ),
        "stage4_python_analytics/README.md": (
            "Stage 4 implementation guide",
            "Retained as the Stage 4 reproduction guide."
        ),
        "stage4_python_analytics/outputs/RESULTS_SUMMARY.md": (
            "Generated Stage 4 findings summary",
            "Retained as a Stage 4-scoped results summary."
        ),
    }

    for path in sorted(ROOT.rglob("*.md")):
        if not path.is_file():
            continue

        relative = path.relative_to(ROOT)

        # Third-party package documentation inside .venv
        # is not part of the project Markdown audit.
        if ".venv" in relative.parts or "venv" in relative.parts:
            continue

        key = relative.as_posix()

        if key in descriptions:
            disposition, result = descriptions[key]
        else:
            disposition = "Included project Markdown; review status not independently reassessed"
            result = "Included in handoff; requires owner review if used in final submission."

        rows.append({
            "Project-relative Markdown path": key,
            "Disposition": disposition,
            "Audit result": result,
        })

    with MARKDOWN_AUDIT.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "Project-relative Markdown path",
                "Disposition",
                "Audit result",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)

    return len(rows)


def create_manifest():
    rows = []

    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue

        relative = path.relative_to(ROOT)
        # Exclude local environments, Python caches, and temporary backups.
        excluded_dirs = {".venv", "venv", "__pycache__"}

        if (
            any(part in excluded_dirs for part in relative.parts)
            or relative.suffix.lower() in {".pyc", ".pyo", ".bak"}
        ):
            continue

        # A manifest cannot contain a reliable hash of itself.
        if relative == Path("FILE_MANIFEST.csv"):
            continue

        rows.append({
            "Package-relative path": relative.as_posix(),
            "Classification": classify_file(relative),
            "Size_bytes": path.stat().st_size,
            "SHA256": sha256_file(path),
        })

    rows.sort(key=lambda item: item["Package-relative path"].lower())

    with MANIFEST.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "Package-relative path",
                "Classification",
                "Size_bytes",
                "SHA256",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)

    return len(rows)


def main():
    print("=" * 60)
    print("BIDM STAGE 1–5 HANDOFF METADATA REFRESH")
    print("=" * 60)

    if not (ROOT / "Stage5_Data_Mining").is_dir():
        raise FileNotFoundError("Stage5_Data_Mining folder was not found.")

    if not (ROOT / "README_HANDOFF.md").is_file():
        raise FileNotFoundError("README_HANDOFF.md was not found.")

    markdown_count = audit_markdown()
    manifest_count = create_manifest()

    print(f"[PASS] Markdown audit refreshed: {markdown_count} files.")
    print(f"[PASS] File manifest refreshed: {manifest_count} files.")
    print("[PASS] SHA-256 hashes generated.")
    print("[INFO] FILE_MANIFEST.csv excludes its own hash by design.")
    print(f"\nProject root: {ROOT}")
    print("METADATA REFRESH COMPLETED.")


if __name__ == "__main__":
    main()
