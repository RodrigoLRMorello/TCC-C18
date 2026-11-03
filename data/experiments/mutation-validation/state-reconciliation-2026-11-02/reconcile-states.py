"""Reconcile dated evidence without changing historical attempts or the corpus."""
from __future__ import annotations

from collections import Counter
import csv
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import shutil

from mutation_analysis.resources import controller_digest


ROOT = Path.cwd()
CAMPAIGN = ROOT / "tools/mutation-analysis/projects/campaign-2026-10-31"
RECORD = ROOT / "data/experiments/mutation-validation/state-reconciliation-2026-11-02"
CHECKS = ROOT / "data/experiments/mutation-validation/commons-text-unicode-2026-11-02"
EVIDENCE = RECORD.relative_to(ROOT).as_posix()


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write(path: Path, document: dict) -> None:
    path.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


previous_csv = RECORD / "previous-environment-status.csv"
if not previous_csv.exists():
    shutil.copyfile(CAMPAIGN / "environment-status.csv", previous_csv)
inventory = list(csv.DictReader((CAMPAIGN / "inventory.csv").open(encoding="utf-8")))
old_rows = {row["project_id"]: row for row in csv.DictReader(previous_csv.open(encoding="utf-8"))}
now = datetime.now(timezone.utc).isoformat()
rows = {}
for entry in inventory:
    project = entry["project_id"]
    old = old_rows[project]
    rows[project] = {
        "project_id": project, "recipe_state": old["recipe_state"],
        "scopes": "not-run", "baseline": "not-run", "qualification": "not-run",
        "execution_ready": False, "observation": "Receita executável e validação nativa pendentes.",
        "readiness_state": "recipe-pending", "collection_state": "not-run",
        "scientific_acceptance": "not-evaluated", "archive_state": "not-run",
        "cleanup_state": "not-run", "import_restoration_state": "not-checked",
        "qualification_timeout_contract": "not-run",
        "evidence_ref": "tools/mutation-analysis/projects/campaign-2026-10-31/inventory.csv",
        "as_of_utc": now,
    }
    if old["recipe_state"] == "environment-decision-deferred":
        rows[project].update(readiness_state="environment-decision-deferred",
                             observation="Escolha do runtime adiada pelo autor; projeto mantido no corpus.")
    if project == "closure-compiler":
        rows[project].update(readiness_state="adapter-needed",
                             observation="Integração Bazel pendente; adaptador atual cobre Maven/Gradle.")
    if project in {"spring-framework", "pandas"}:
        rows[project].update(readiness_state="recipe-pending-special-environment",
                             observation="Requisitos inspecionados; receita, baseline e qualificação pendentes.")

previous = read(RECORD / "previous-batch-status.json")
current = read(RECORD / "current-batch-status.json")
for document, evidence, contract in (
    (previous, EVIDENCE + "/previous-batch-status.json", "legacy-per-test"),
    (current, EVIDENCE + "/current-batch-status.json", "total-mutant-60s"),
):
    for worker in document["workers"]:
        for result in worker.get("results", []):
            project = result["project_id"]
            row = rows[project]
            row.update(recipe_state="frozen-inputs-created", scopes="complete", baseline="complete",
                       qualification="complete", collection_state=result["execution_state"],
                       scientific_acceptance=result["scientific_acceptance"],
                       archive_state=result["archive_state"], cleanup_state=result.get("cleanup_state", "not-checked"),
                       qualification_timeout_contract=("legacy-total-mutant-600s"
                           if contract == "legacy-per-test" and next(item for item in inventory
                               if item["project_id"] == project)["language"] == "python" else contract), evidence_ref=evidence,
                       readiness_state="requires-requalification",
                       observation="Resultado do lote anterior preservado; novos insumos exigem requalificação.")
            if contract == "total-mutant-60s" and result["execution_state"] == "completed":
                row.update(readiness_state="collected", observation="Coleta oficial de 60s concluída e aceita no controlador congelado; pacote S3 verificado e limpeza concluída.")
        task = worker.get("current_task")
        if task:
            row = rows[task["project_id"]]
            launcher = worker.get("launcher_status") or {}
            row.update(recipe_state="frozen-inputs-created", evidence_ref=evidence,
                       qualification_timeout_contract=contract,
                       readiness_state="collecting" if worker.get("stage") == "collect" else "preparing",
                       collection_state="running" if worker.get("stage") == "collect" else "not-run",
                       scientific_acceptance="not-evaluated", archive_state="pending", cleanup_state="pending",
                       observation=f"Worker ativo: {launcher.get('phase', worker.get('stage'))}/{launcher.get('stage', '-')}; tentativa anterior preservada.")
            if worker.get("stage") == "collect":
                row.update(scopes="complete", baseline="complete", qualification="complete")

rows["httpx"].update(recipe_state="pilot-recipe-available", scopes="complete", baseline="complete",
    qualification="complete", readiness_state="requires-requalification",
    collection_state="pilot-completed", scientific_acceptance="accepted-pilot-only",
    archive_state="verified-pilot-only", import_restoration_state="verified-pilot-only",
    qualification_timeout_contract="legacy-total-mutant-600s",
    evidence_ref="data/experiments/mutation-validation/pilot-2026-10-31/validation.json",
    observation="Piloto importado/restaurado; preparação e coleta da campanha com 60s ainda pendentes.")
fastapi = read(RECORD / "fastapi-attempt-5.json")
assert fastapi["state"] == "complete" and fastapi["mutant_timeout_seconds"] == 600
rows["fastapi"].update(recipe_state="frozen-inputs-created", scopes="complete", baseline="complete",
    qualification="complete", readiness_state="requires-requalification",
    qualification_timeout_contract="legacy-total-mutant-600s", evidence_ref=EVIDENCE + "/fastapi-attempt-5.json",
    archive_state="local-technical-evidence-verified",
    observation="Attempt-5 concluiu com 600s; 4732 testes passaram. Nova qualificação de 60s autorizada na primeira VM liberada; conferir acompanhamento antes de disparar.")
fastapi_live = ROOT / "data/experiments/mutation-validation/fastapi-60s-vm-2026-11-02/current-status.json"
if fastapi_live.exists():
    live = read(fastapi_live)
    launcher = live.get("launcher_status") or {}
    stages = {stage["stage"]: stage["exit_code"] for stage in launcher.get("stages", [])}
    rows["fastapi"].update(
        scopes="complete" if stages.get("scopes") == 0 else "not-run",
        baseline="complete" if stages.get("baseline") == 0 else "not-run",
        qualification="complete" if stages.get("qualify") == 0 else
            "running" if launcher.get("stage") == "qualify" else "not-run",
        readiness_state="preparing-on-vm", qualification_timeout_contract="total-mutant-60s",
        archive_state="pending", evidence_ref=fastapi_live.relative_to(ROOT).as_posix(),
        observation="Nova preparação de 60s iniciada na VM liberada pelo Jinja: " +
            str(launcher.get("stage", live["preparation_status"]["stage"])) +
            "; tentativa antiga de 600s preservada separadamente.",
    )
    external = live["preparation_status"]
    if external["state"] == "completed" and not launcher:
        rows["fastapi"].update(readiness_state="launch-needs-verification",
            observation="Lançamento terminou sem controles de preparação; não comprova baseline ou qualificação.")
    elif external["state"] == "failed" or launcher.get("state") == "failed":
        rows["fastapi"].update(readiness_state="blocked",
            observation="Preparação de 60s falhou; preservar a tentativa e verificar os controles nativos.")
    elif external["state"] == "completed" and launcher.get("state") == "completed":
        rows["fastapi"].update(execution_ready=True, readiness_state="qualified-on-vm",
            qualification="complete", observation="Preparação de 60s concluída na VM; conferir decisão nativa e evidências antes de coletar.")
        validation_path = fastapi_live.parent / "validation.json"
        if validation_path.exists():
            final = read(validation_path)
            if final["archive"].get("member_checksums_verified"):
                rows["fastapi"].update(archive_state="technical-evidence-verified",
                    evidence_ref=validation_path.relative_to(ROOT).as_posix(),
                    observation="Qualificação de 60s concluída na VM; 15 mutantes mortos e 3 timeouts inconclusivos. Evidências verificadas; imagem/workspace preservados no EBS. Coleta oficial não iniciada.")

commons = read(CHECKS / "validation.json") if (CHECKS / "validation.json").exists() else None
row = rows["commons-text"]
row.update(recipe_state="offline-test-adaptations", scopes="complete", baseline="complete",
    qualification="running" if commons is None else commons["qualification_state"],
    readiness_state="qualifying", qualification_timeout_contract="total-mutant-60s",
    evidence_ref=(CHECKS / "validation.json").relative_to(ROOT).as_posix(),
    observation="Nova qualificação local após correção restrita dos escapes Unicode; evidências anteriores preservadas.")
if commons:
    ready = commons["qualification_state"] == "complete" and commons.get("collection_decision") == "ready-for-collection"
    row.update(execution_ready=ready, readiness_state="qualified-local" if ready else "blocked",
               archive_state="local-technical-evidence-verified",
               observation="Qualificação local com 60s concluída; novo preparo na VM deve validar ambiente e insumos antes da coleta."
               if ready else "Nova qualificação bloqueada: " + str(commons.get("qualification_reason")))

assert len(rows) == 44 and set(rows) == {entry["project_id"] for entry in inventory}
assert all((ROOT / row["evidence_ref"]).is_file() for row in rows.values())
assert sum(Path(ROOT / "tools/mutation-analysis/projects" / (project + ".json")).is_file() for project in rows) == 7
assert rows["jinja"]["readiness_state"] == "collected"
assert all(not row["execution_ready"] or row["qualification"] == "complete" for row in rows.values())
ordered = [rows[entry["project_id"]] for entry in inventory]
summary = dict(Counter(row["readiness_state"] for row in ordered))
document = {"schema_version": 1, "as_of_utc": now, "controller_sha256": controller_digest(),
    "scope": "Current operational projection; archived attempts retain their own controller/configuration and acceptance.",
    "execution_ready_definition": "Qualified candidate available for a later execution. Local candidates require fresh VM preparation; VM-qualified candidates require the preserved environment and input identity. Collected/running projects are not new dispatch candidates. Technical readiness is separate from scientific acceptance and timeout adequacy.",
    "anchor_cutoff_utc": "2026-10-31T19:41:33+00:00", "project_count": 44,
    "recipe_count": 7, "missing_recipe_count": 37, "counts": summary, "projects": ordered}
write(RECORD / "project-states.json", document)
output = io.StringIO(newline="")
writer = csv.DictWriter(output, fieldnames=list(ordered[0]), lineterminator="\n")
writer.writeheader()
for row in ordered:
    writer.writerow({**row, "execution_ready": str(row["execution_ready"]).lower()})
for destination in [RECORD / "environment-status.csv", CAMPAIGN / "environment-status.csv"]:
    destination.write_text(output.getvalue(), encoding="utf-8", newline="\n")
print(json.dumps({"projects": len(rows), "counts": summary, "recipes": 7, "missing_recipes": 37}, indent=2))
