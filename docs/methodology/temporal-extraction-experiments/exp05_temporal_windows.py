import argparse
import calendar
import csv
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

# Evita erro ao imprimir acentos ou emojis no terminal do Windows
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

parser = argparse.ArgumentParser(description="Experimento 5: protótipo das janelas temporais.")
parser.add_argument("repo", type=Path, help="caminho do clone completo do tornado")
parser.add_argument("--output", type=Path, required=True, help="CSV a gerar, no formato temporal-scopes.csv")
arguments = parser.parse_args()
REPO_PATH = arguments.repo.resolve()
OUTPUT_CSV = arguments.output.resolve()
UNIT_ID = "python-general"
MONTH_WINDOWS = (3, 6, 9, 12)
ALL_WINDOWS = ("full", *MONTH_WINDOWS)
# Detecção de renomeação e cópia a 50%, incluindo arquivos não modificados como origem
DIFF_OPTIONS = ("-M50%", "-C50%", "--find-copies-harder")


def git(*args):
    """Roda um comando git no clone do tornado e devolve a saída como texto."""
    result = subprocess.run(
        ["git", "-C", REPO_PATH, *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return result.stdout


def to_date(timestamp):
    return datetime.fromtimestamp(timestamp, tz=timezone.utc)


def utc_text(date):
    return date.strftime("%Y-%m-%dT%H:%M:%SZ")


def subtract_months(date, months):
    """Volta N meses no calendário. Se o dia não existir no mês de destino, usa o último dia."""
    month_index = date.month - 1 - months
    year = date.year + month_index // 12
    month = month_index % 12 + 1
    day = min(date.day, calendar.monthrange(year, month)[1])
    return date.replace(year=year, month=month, day=day)


def is_production(path):
    """Código de produção do tornado: .py dentro de tornado/, fora de tornado/test/."""
    return (
        path.startswith("tornado/")
        and not path.startswith("tornado/test/")
        and path.endswith(".py")
    )


start = time.perf_counter()

# ----------------------------------------------------------------------------
# Passo 1: a âncora e os arquivos de produção que existem nela
# ----------------------------------------------------------------------------
anchor_sha = git("rev-parse", "HEAD").strip()
production_files = sorted(
    path for path in git("ls-tree", "-r", "--name-only", anchor_sha).splitlines()
    if is_production(path)
)

# ----------------------------------------------------------------------------
# Passo 2: o histórico da linha principal, com o diff de cada commit contra o pai 1
# ----------------------------------------------------------------------------
# Um único comando git: --first-parent segue só a linha principal e
# --diff-merges=first-parent faz os merges mostrarem o diff contra o pai 1.
log_output = git(
    "log", "--first-parent", "--diff-merges=first-parent", "--raw", "--no-abbrev",
    *DIFF_OPTIONS, "--format=commit %H %ct %P%x09%s", anchor_sha,
)

commits = []  # (hash, data_unix, é_merge, [alterações])
subject_of = {}  # hash -> primeira linha da mensagem do commit
for line in log_output.splitlines():
    if line.startswith("commit "):
        header, subject = line.split("\t", 1)
        _, sha, timestamp, *parents = header.split()
        commits.append((sha, int(timestamp), len(parents) > 1, []))
        subject_of[sha] = subject
    elif line.startswith(":"):
        # Formato: ":modo_antigo modo_novo blob_antigo blob_novo STATUS<tab>caminho(s)"
        metadata, *paths = line.split("\t")
        _, _, old_blob, new_blob, status = metadata.split()
        commits[-1][3].append((status[0], old_blob, new_blob, paths))

# ----------------------------------------------------------------------------
# Passo 3: percorrer do commit mais novo para o mais antigo, seguindo a linhagem
# ----------------------------------------------------------------------------
anchor_name_of = {path: path for path in production_files}  # nome naquele ponto -> nome na âncora
modifications = {path: [] for path in production_files}      # nome na âncora -> [(distância, hash, data)]

for distance, (sha, timestamp, _, changes) in enumerate(commits):
    older_names = {}  # renomeações: nome antigo -> nome na âncora, aplicadas depois deste commit
    lineage_ends = set()
    for status, old_blob, new_blob, paths in changes:
        if status == "D":
            continue  # arquivo apagado: não existe na âncora com esse histórico
        anchor_path = anchor_name_of.get(paths[-1])
        if anchor_path is None:
            continue  # não pertence à linhagem de nenhum arquivo de produção da âncora
        if status == "M" and old_blob == new_blob:
            continue  # só a permissão mudou: não conta como modificação
        modifications[anchor_path].append((distance, sha, timestamp))
        if status == "R":
            older_names[paths[0]] = anchor_path  # antes deste commit, o arquivo tinha outro nome
            lineage_ends.add(paths[-1])
        elif status in ("A", "C"):
            lineage_ends.add(paths[-1])  # criado ou copiado aqui: a linhagem começa neste commit
    for path in lineage_ends:
        del anchor_name_of[path]
    anchor_name_of.update(older_names)

# ----------------------------------------------------------------------------
# Passo 4: montar as cinco janelas
# ----------------------------------------------------------------------------
anchor_date = to_date(commits[0][1])
cutoffs = {months: subtract_months(anchor_date, months) for months in MONTH_WINDOWS}
merge_shas = {sha for sha, _, is_merge, _ in commits if is_merge}

scopes = {}  # janela -> {arquivo: (distância, hash, data) da evidência}
for window in ALL_WINDOWS:
    scope = {}
    for path in production_files:
        eligible = [
            modification for modification in modifications[path]
            if window == "full" or cutoffs[window] <= to_date(modification[2]) <= anchor_date
        ]
        if eligible:
            scope[path] = min(eligible)  # evidência: a modificação mais próxima da âncora
    scopes[window] = scope

# ----------------------------------------------------------------------------
# Passo 5: validar as regras do plano
# ----------------------------------------------------------------------------
chain = [set(scopes[window]) for window in (3, 6, 9, 12, "full")]
nested = all(smaller <= larger for smaller, larger in zip(chain, chain[1:]))
non_empty = all(scopes[months] for months in MONTH_WINDOWS)
proper_subset = any(len(scopes[months]) < len(scopes["full"]) for months in MONTH_WINDOWS)

# ----------------------------------------------------------------------------
# Passo 6: tamanho de cada janela em arquivos e em linhas
# ----------------------------------------------------------------------------
# O clone não foi alterado, então as linhas são lidas direto dos arquivos
lines_of = {path: len(Path(REPO_PATH, path).read_bytes().splitlines()) for path in production_files}
total_files = len(production_files)
total_lines = sum(lines_of.values())

print(f"Âncora: {anchor_sha[:8]} ({utc_text(anchor_date)})")
print(f"Commits percorridos na linha principal: {len(commits)}")
print(f"Arquivos de produção na âncora: {total_files} ({total_lines} linhas)\n")

print(f"{'Janela':<9}{'Corte (UTC)':<23}{'Arquivos':>9}{'% arq.':>9}{'Linhas':>9}{'% linhas':>10}")
for window in ALL_WINDOWS:
    files = scopes[window]
    lines = sum(lines_of[path] for path in files)
    cutoff_label = "-" if window == "full" else utc_text(cutoffs[window])
    label = "full" if window == "full" else f"{window} meses"
    print(f"{label:<9}{cutoff_label:<23}{len(files):>9}{100 * len(files) / total_files:>8.1f}%"
          f"{lines:>9}{100 * lines / total_lines:>9.1f}%")

print("\nValidações:")
print(f"    3 ⊆ 6 ⊆ 9 ⊆ 12 ⊆ full:                   {'ok' if nested else 'FALHOU'}")
print(f"    nenhuma janela restrita vazia:           {'ok' if non_empty else 'FALHOU'}")
print(f"    alguma janela menor que full:            {'ok' if proper_subset else 'FALHOU'}")

twelve_months = scopes[12]
through_merges = sum(1 for _, sha, _ in twelve_months.values() if sha in merge_shas)
print(f"\nNa janela de 12 meses, {through_merges} de {len(twelve_months)} evidências são commits de merge.")

print("\nArquivos da janela de 3 meses e a evidência de cada um:")
for path, (distance, sha, timestamp) in sorted(scopes[3].items()):
    kind = "merge" if sha in merge_shas else "commit comum"
    print(f"    {path:<32} {sha[:8]} ({kind}, {to_date(timestamp):%Y-%m-%d}, distância {distance})")

print("\nO que colocou arquivos novos em cada janela (em relação à janela anterior):")
previous_files = set()
for window in (3, 6, 9, 12, "full"):
    new_files = set(scopes[window]) - previous_files
    label = "full" if window == "full" else f"{window} meses"
    print(f"    {label}: {len(new_files)} arquivos novos")
    files_per_commit = {}
    for path in new_files:
        _, sha, timestamp = scopes[window][path]
        files_per_commit.setdefault((sha, timestamp), []).append(path)
    ranking = sorted(files_per_commit.items(), key=lambda item: -len(item[1]))
    for (sha, timestamp), paths in ranking[:3]:
        print(f"        {len(paths):>2} arquivo(s) por {sha[:8]} ({to_date(timestamp):%Y-%m-%d}): {subject_of[sha]}")
    previous_files = set(scopes[window])

# ----------------------------------------------------------------------------
# Passo 7: gravar o CSV no formato temporal-scopes.csv do plano (Seção 7.3)
# ----------------------------------------------------------------------------
with open(OUTPUT_CSV, "w", encoding="utf-8", newline="") as csv_file:
    writer = csv.writer(csv_file, lineterminator="\n")
    writer.writerow([
        "unit_id", "window", "source_path", "anchor_sha", "cutoff_utc",
        "evidence_commit_sha", "evidence_committer_date_utc",
        "evidence_first_parent_distance", "source_loc",
    ])
    for window in ALL_WINDOWS:
        cutoff_value = "" if window == "full" else utc_text(cutoffs[window])
        for path, (distance, sha, timestamp) in sorted(scopes[window].items()):
            writer.writerow([
                UNIT_ID, window, path, anchor_sha, cutoff_value,
                sha, utc_text(to_date(timestamp)), distance, lines_of[path],
            ])

print(f"\nCSV gravado em {OUTPUT_CSV}")
print(f"Tempo total: {time.perf_counter() - start:.1f} segundos")
