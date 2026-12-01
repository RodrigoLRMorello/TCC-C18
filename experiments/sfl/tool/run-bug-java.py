"""Java version of run-bug.py: ranking, windows and metrics for one Defects4J bug.

Usage:
    python run-bug-java.py --project Csv --bug 1 \
        --jaguar-xml ../bugs/csv-1/maven-jaguar/jaguar2.xml \
        --repo ../repos/commons-csv --src-dir src/main/java

The spectrum comes ready from Jaguar2 (rules §2: Jaguar2 0.0.2 via Maven): jaguar2.csv
(next to the XML) has the four counts of every (class, line) with Ochiai > 0, and
jaguar2.xml has the totals of failing and passing tests and the source files (see
load_jaguar for why the XML counts are not used). Everything after that (formulas, ranking, ground
truth, windows, metrics and the output files) is the Python tool, unchanged:
the evaluation and the CSV writers are loaded from run-bug.py.

Inputs:
    --jaguar-xml   target/jaguar2.xml of the Maven run on the buggy version
    --repo         full clone of the project (file history for the windows)
    --src-dir      production source folder (defects4j export -p dir.src.classes)
    <inventory-dir>/<project>-inventory.csv and <project>-triage.csv (stages 1 and 2)

Outputs (in --out-dir), the same files as run-bug.py, so the consolidation reads both:
    <project>-<bug>-results.csv   one row per window x formula (rules §6)
    <project>-<bug>-ranking.csv   audit table of the full ranking
    <project>-<bug>-status.json   ranked or not (C2), F, P, size of the full ranking

Exit codes: 0 ok, 1 error, 2 bug not ranked (rule C2), 3 bug not eligible.
"""

import argparse
import csv
import importlib.util
import json
import sys
import xml.etree.ElementTree as ElementTree
from pathlib import Path

from sfltool.formulas import FORMULAS, Counts, score
from sfltool.metrics import parse_ground_truth
from sfltool.windows import WindowError, last_real_change, parse_utc, smallest_window

HERE = Path(__file__).resolve().parent


def load_python_runner():
    """run-bug.py has a hyphen in its name, so it is loaded from its path."""
    spec = importlib.util.spec_from_file_location("run_bug", HERE / "run-bug.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


runner = load_python_runner()
RunError = runner.RunError


def load_jaguar(xml_path, src_dir):
    """jaguar2.csv (counts per class) + jaguar2.xml (totals, source files) ->
    (F, P, {(path, line, class): Counts}).

    The counts come from the CSV because the XML adds up the classes that share a
    line: in Csv-16, CSVParser.java:523 (`return new Iterator<CSVRecord>() {`) belongs
    to CSVParser and to the anonymous CSVParser$1; the CSV has cef 1 for each, the XML
    has cef 2 with a single failing test. So, as Jaguar2 itself ranks them, a line
    shared by two classes is two entries of the ranking (one per class).

    Rule C3: the file of a class is <src-dir>/<package>/<outer class>.java, so inner
    and anonymous classes (Outer$1) belong to the file of the outer class; every file
    obtained this way must be one of the source files listed in the XML.
    """
    report = ElementTree.parse(xml_path).getroot()
    tests = report.find("tests")
    if tests is None:
        raise RunError(f"{xml_path.name}: no <tests> element")
    failed, passed = int(tests.get("fail")), int(tests.get("pass"))
    if failed == 0:
        raise RunError(f"{xml_path.name}: no failing test, nothing to rank")
    xml_files = {f"{package.get('name')}/{source.get('name')}"
                 for package in report.iter("package") for source in package.iter("sourcefile")}

    csv_path = xml_path.with_suffix(".csv")
    ranked = {}
    with open(csv_path, encoding="utf-8", newline="") as handle:
        for name, line, cef, cnf, cep, cnp, _ in csv.reader(handle):
            ef, nf, ep, np_ = int(cef), int(cnf), int(cep), int(cnp)
            package, _, simple = name.rpartition("/")
            relative = outer_class_file(package, simple, xml_files)
            if relative is None:
                raise RunError(f"class {name}: no source file of the XML for it")
            # Jaguar2 exports only lines with Ochiai > 0, i.e. ef > 0 (rule C6).
            if not (0 < ef <= failed and ef + nf == failed and ep + np_ == passed):
                raise RunError(f"impossible counts at {name}:{line}")
            key = (f"{src_dir.strip('/')}/{relative}", int(line), name)
            if key in ranked:
                raise RunError(f"line listed twice: {key}")
            ranked[key] = Counts(ef=ef, ep=ep, nf=nf, np=np_)
    return failed, passed, ranked


def outer_class_file(package, simple, xml_files):
    """<package>/<outer class>.java for a class name, or None.

    The outer class is the shortest prefix of the name, cut before a '$', that is a
    source file of the XML: Outer$1 -> Outer.java, and Gson's top-level classes whose
    names start with '$' keep their name ($Gson$Preconditions -> $Gson$Preconditions.java).
    """
    cuts = [i for i, char in enumerate(simple) if char == "$" and i > 0] + [len(simple)]
    for cut in cuts:
        relative = f"{package}/{simple[:cut]}.java"
        if relative in xml_files:
            return relative
    return None


def check_against_triage(triage, last_change):
    """The clone must give the same dates as stage 2 for the ground-truth files."""
    for item in filter(None, triage["ultima_modificacao"].split(";")):
        path, _, date = item.partition("=")
        if path in last_change and last_change[path] != parse_utc(date):
            raise RunError(f"{path}: clone history differs from the triage ({date})")


def run(args):
    prefix = args.project.lower()
    inventory = runner.read_row(args.inventory_dir / f"{prefix}-inventory.csv", args.bug)
    triage = runner.read_row(args.inventory_dir / f"{prefix}-triage.csv", args.bug)
    if triage["elegivel"] != "sim" and not args.force:
        print(f"bug {args.bug} not eligible: {triage['motivo']}", file=sys.stderr)
        return 3

    src_dir = args.src_dir
    if src_dir is None:  # the source folder can change within a project (Codec)
        summary = args.jaguar_xml.resolve().parent.parent / "prepare-summary.json"
        if not summary.exists():
            raise RunError(f"no --src-dir and no {summary}")
        src_dir = json.loads(summary.read_text(encoding="utf-8"))["src_dir"]
    failed, passed, ranked = load_jaguar(args.jaguar_xml, src_dir)
    if failed != int(inventory["n_testes_falhando"]):
        print(f"note: {failed} failing tests in Jaguar2, {inventory['n_testes_falhando']} "
              f"in Defects4J", file=sys.stderr)
    # Rule C1: in Java the unit is the line, so the ground truth is used as is; a
    # ground-truth line shared by two classes matches both entries of the ranking.
    truth_lines = set(parse_ground_truth(inventory["linhas_gabarito"]))
    truth = {key for key in ranked if key[:2] in truth_lines}
    ranked_lines = sorted({key[:2] for key in truth})

    args.out_dir.mkdir(parents=True, exist_ok=True)
    out = f"{prefix}-{args.bug}"
    status = {"projeto": inventory["projeto"], "bug": args.bug,
              "status": "ranqueado" if truth else "nao ranqueado (C2)",
              "testes_falhando": failed, "testes_aprovados": passed,
              "linhas_ranking_completo": len(ranked),
              "gabarito_comandos": [f"{p}:{l}" for p, l in sorted(truth_lines)],
              "gabarito_ranqueado": [f"{p}:{l}" for p, l in ranked_lines]}
    with open(args.out_dir / f"{out}-status.json", "w", encoding="utf-8") as handle:
        json.dump(status, handle, indent=2, ensure_ascii=False)
    if not truth:
        print(f"bug {args.bug}: not ranked (C2); ground truth {sorted(truth_lines)}",
              file=sys.stderr)
        return 2

    anchor = parse_utc(inventory["data_ancora_utc"])
    paths = sorted({key[0] for key in ranked} | {path for path, _ in truth_lines})
    last_change = {path: last_real_change(args.repo, inventory["commit_buggy"], path)
                   for path in paths}
    check_against_triage(triage, last_change)
    file_window = {path: smallest_window(anchor, date) for path, date in last_change.items()}

    rows = runner.evaluate(inventory["projeto"], args.bug, ranked, truth, file_window)
    runner.write_csv(args.out_dir / f"{out}-results.csv", runner.RESULT_COLUMNS, rows)
    runner.write_csv(args.out_dir / f"{out}-ranking.csv", runner.RANKING_COLUMNS + ["classe"], [
        {"arquivo": path, "linha": line, "ef": c.ef, "ep": c.ep, "nf": c.nf, "np": c.np,
         **{name: score(name, c) for name in FORMULAS},
         "ultima_modificacao_arquivo": last_change[path].strftime("%Y-%m-%dT%H:%M:%SZ"),
         "menor_janela_arquivo": file_window[path],
         "gabarito": "sim" if (path, line, cls) in truth else "nao", "classe": cls}
        for (path, line, cls), c in sorted(ranked.items())])

    shared = len(ranked) - len({key[:2] for key in ranked})
    print(f"ground truth {sorted(truth_lines)}; ranked as {sorted(truth)}")
    if shared:
        print(f"note: {shared} line(s) shared by two classes count as separate entries")
    for path in sorted({key[0] for key in ranked}):
        lines = sum(1 for key in ranked if key[0] == path)
        print(f"  {Path(path).name:<28} {lines:>4} linhas, ultima modificacao real "
              f"{last_change[path]:%Y-%m-%d}, menor janela {file_window[path]}")
    print(f"{out}: F={failed} P={passed}, {len(ranked)} linhas no ranking completo")
    for row in rows:
        if row["formula"] == "ochiai":
            print(f"  janela {row['janela']!s:>8}: {row['linhas_no_ranking']:>5} linhas, "
                  f"posicao {row.get('posicao_otimista', '-')}/{row.get('posicao_media', '-')}"
                  f"/{row.get('posicao_pessimista', '-')} (ochiai)")
    return 0


def main():
    parser = argparse.ArgumentParser(description="SFL ranking and windows for one Java bug")
    parser.add_argument("--project", required=True, help="Defects4J project id, e.g. Csv")
    parser.add_argument("--bug", required=True, type=int)
    parser.add_argument("--jaguar-xml", required=True, type=Path)
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--src-dir", help="e.g. src/main/java (default: prepare-summary.json)")
    parser.add_argument("--inventory-dir", type=Path, default=HERE.parent / "inventory")
    parser.add_argument("--out-dir", type=Path, default=HERE.parent / "results")
    parser.add_argument("--force", action="store_true", help="run a non-eligible bug too")
    args = parser.parse_args()
    try:
        return run(args)
    except (RunError, WindowError, FileNotFoundError, ValueError,
            ElementTree.ParseError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
