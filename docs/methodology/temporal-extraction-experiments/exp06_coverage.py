import argparse
import csv
import json
import re
import subprocess
import sys
import time
from pathlib import Path

# Evita erro ao imprimir acentos ou emojis no terminal do Windows
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

parser = argparse.ArgumentParser(description="Experimento 6: cobertura restrita à janela de 3 meses.")
parser.add_argument("repo", type=Path, help="caminho do clone completo do tornado")
parser.add_argument("--scopes", type=Path, required=True, help="CSV gerado pelo experimento 5")
parser.add_argument("--output-dir", type=Path, required=True, help="pasta para logs, dados e relatórios")
arguments = parser.parse_args()
# Caminhos absolutos, porque os comandos rodam com o clone do tornado como diretório atual
REPO_PATH = arguments.repo.resolve()
SCOPES_CSV = arguments.scopes.resolve()
OUTPUT_DIR = arguments.output_dir.resolve()
TEST_COMMAND = ["-m", "tornado.test.runtests"]

try:
    import coverage  # só confirma que o coverage.py está instalado neste Python
except ImportError:
    sys.exit("Instale o coverage.py (pip install coverage) e rode o script com esse mesmo Python.")


def run_suite(label, arguments, log_name):
    """Roda um comando Python dentro do clone do tornado, mede o tempo e guarda o log."""
    start = time.perf_counter()
    result = subprocess.run(
        [sys.executable, *arguments],
        cwd=REPO_PATH,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    duration = time.perf_counter() - start
    output = result.stdout + result.stderr
    (OUTPUT_DIR / log_name).write_text(output, encoding="utf-8")

    # O tornado encerra com código 1 quando algo é logado; o resumo dos testes é o que vale
    tests = re.search(r"^Ran (\d+) tests", output, re.MULTILINE)
    outcome = re.search(r"^(OK.*|FAILED.*)$", output, re.MULTILINE)
    print(f"    {label:<34} {duration:>6.1f} s | "
          f"{tests.group(1) if tests else '?'} testes | {outcome.group(1) if outcome else 'sem resumo'}")
    return duration


def run_with_coverage(label, omit_patterns, name):
    """Roda a suíte completa medindo cobertura só dos arquivos não omitidos."""
    data_file = OUTPUT_DIR / f"{name}.coverage"
    duration = run_suite(label, [
        "-m", "coverage", "run",
        f"--rcfile={CONFIG_FILE}",
        f"--data-file={data_file}",
        "--source=tornado",
        f"--omit={','.join(omit_patterns)}",
        *TEST_COMMAND,
    ], f"{name}.log")

    json_file = OUTPUT_DIR / f"{name}.json"
    subprocess.run(
        [sys.executable, "-m", "coverage", "json",
         f"--rcfile={CONFIG_FILE}", f"--data-file={data_file}", "-o", str(json_file)],
        cwd=REPO_PATH,
        capture_output=True,
        check=True,
    )
    report = json.loads(json_file.read_text(encoding="utf-8"))
    # O coverage devolve caminhos com "\" no Windows: normaliza para "/"
    files = {path.replace("\\", "/"): data for path, data in report["files"].items()}
    return duration, files


def line_coverage(paths, files):
    """Soma linhas executáveis e cobertas de um conjunto de arquivos."""
    executable = sum(files[path]["summary"]["num_statements"] for path in paths if path in files)
    covered = sum(files[path]["summary"]["covered_lines"] for path in paths if path in files)
    return executable, covered, (100 * covered / executable if executable else 0.0)


# ----------------------------------------------------------------------------
# Preparação: arquivos de cada janela (do experimento 5) e configuração do coverage
# ----------------------------------------------------------------------------
with SCOPES_CSV.open(encoding="utf-8", newline="") as csv_file:
    rows = list(csv.DictReader(csv_file))
production_files = sorted(row["source_path"] for row in rows if row["window"] == "full")
window_files = sorted(row["source_path"] for row in rows if row["window"] == "3")
outside_window = [path for path in production_files if path not in window_files]

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
# Configuração própria, para não usar a do tornado (que omite tornado/platform/ e mede branches)
CONFIG_FILE = OUTPUT_DIR / "coverage.ini"
CONFIG_FILE.write_text("[run]\nbranch = False\nrelative_files = True\n", encoding="utf-8")

print(f"coverage {coverage.__version__} | {len(production_files)} arquivos de produção | "
      f"{len(window_files)} na janela de 3 meses\n")

# ----------------------------------------------------------------------------
# Parte A: três execuções da suíte completa
# ----------------------------------------------------------------------------
print("=== PARTE A: três execuções da suíte completa de testes ===\n")
plain_duration = run_suite("sem cobertura", TEST_COMMAND, "plain.log")
full_duration, full_files = run_with_coverage(
    "cobertura do repositório inteiro", ["tornado/test/*"], "full")
window_duration, window_files_run = run_with_coverage(
    "cobertura só da janela de 3 meses", ["tornado/test/*", *outside_window], "window3")

print(f"\n    custo extra da cobertura completa:     {full_duration - plain_duration:+.1f} s "
      f"({100 * (full_duration - plain_duration) / plain_duration:+.0f}%)")
print(f"    diferença da restrita para a completa: {window_duration - full_duration:+.1f} s "
      f"({100 * (window_duration - full_duration) / full_duration:+.0f}%)")

# ----------------------------------------------------------------------------
# Parte B: derivar da execução completa x executar restrito
# ----------------------------------------------------------------------------
print("\n=== PARTE B: janela de 3 meses, derivada da completa x execução restrita ===\n")
print(f"    {'arquivo':<28}{'executáveis':>12}{'cobertas (derivado)':>21}{'cobertas (restrito)':>21}   igual?")

differences = 0
for path in window_files:
    derived = full_files.get(path)
    restricted = window_files_run.get(path)
    if derived is None or restricted is None:
        print(f"    {path:<28} ausente em um dos relatórios")
        differences += 1
        continue
    same = (
        set(derived["executed_lines"]) == set(restricted["executed_lines"])
        and set(derived["missing_lines"]) == set(restricted["missing_lines"])
    )
    differences += not same
    print(f"    {path:<28}{derived['summary']['num_statements']:>12}"
          f"{derived['summary']['covered_lines']:>21}{restricted['summary']['covered_lines']:>21}"
          f"   {'sim' if same else 'NÃO'}")

extra = sorted(set(window_files_run) - set(window_files))
derived_total = line_coverage(window_files, full_files)
restricted_total = line_coverage(window_files, window_files_run)
print(f"\n    total derivado: {derived_total[1]} de {derived_total[0]} linhas ({derived_total[2]:.1f}%)")
print(f"    total restrito: {restricted_total[1]} de {restricted_total[0]} linhas ({restricted_total[2]:.1f}%)")
print(f"    arquivos com diferença: {differences}")
print(f"    arquivos fora da janela medidos na execução restrita: {len(extra)} {extra}")

# ----------------------------------------------------------------------------
# Parte C: o código recente está bem coberto?
# ----------------------------------------------------------------------------
print("\n=== PARTE C: cobertura do código recente x do restante (execução completa) ===\n")
for label, paths in (
    ("arquivos da janela de 3 meses", window_files),
    ("demais arquivos de produção", outside_window),
    ("repositório inteiro", production_files),
):
    executable, covered, percent = line_coverage(paths, full_files)
    print(f"    {label:<32} {covered:>6} de {executable:>6} linhas executáveis ({percent:.1f}%)")

not_reported = [path for path in production_files if path not in full_files]
print(f"\n    arquivos de produção ausentes do relatório completo: {len(not_reported)} {not_reported}")

# Arquivos com linhas executáveis, mas nenhuma coberta: vale entender o motivo
zeroed = [
    path for path in production_files
    if path in full_files
    and full_files[path]["summary"]["num_statements"] > 0
    and full_files[path]["summary"]["covered_lines"] == 0
]
print("\n    arquivos com 0 linhas cobertas:")
for path in zeroed:
    where = "na janela" if path in window_files else "fora da janela"
    print(f"        {path} ({full_files[path]['summary']['num_statements']} executáveis, {where})")

print("\n    a mesma comparação, sem os arquivos com 0 linhas cobertas:")
for label, paths in (
    ("arquivos da janela de 3 meses", window_files),
    ("demais arquivos de produção", outside_window),
):
    kept = [path for path in paths if path not in zeroed]
    executable, covered, percent = line_coverage(kept, full_files)
    print(f"    {label:<32} {covered:>6} de {executable:>6} linhas executáveis ({percent:.1f}%)")
print(f"\nLogs e relatórios em {OUTPUT_DIR}")
