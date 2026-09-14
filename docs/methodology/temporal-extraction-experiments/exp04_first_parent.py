import argparse
import calendar
import subprocess
import sys
from datetime import datetime, timezone

# Evita erro ao imprimir acentos ou emojis no terminal do Windows
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

parser = argparse.ArgumentParser(description="Experimento 4: linha principal e commits de pull requests.")
parser.add_argument("repo", help="caminho do clone completo do tornado")
REPO_PATH = parser.parse_args().repo
SECONDS_PER_DAY = 86400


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


def parse_log(output):
    """Converte linhas "hash data pais..." em tuplas (hash, data_unix, [pais])."""
    commits = []
    for line in output.splitlines():
        sha, timestamp, *parents = line.split()
        commits.append((sha, int(timestamp), parents))
    return commits


def to_date(timestamp):
    return datetime.fromtimestamp(timestamp, tz=timezone.utc)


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


all_commits = parse_log(git("log", "--format=%H %ct %P"))
main_line = parse_log(git("log", "--first-parent", "--format=%H %ct %P"))

# ----------------------------------------------------------------------------
# Parte A: quanto do histórico fica na linha principal
# ----------------------------------------------------------------------------
print("=== PARTE A: linha principal x branches dos PRs ===\n")

only_in_branches = len(all_commits) - len(main_line)
print(f"Commits no histórico inteiro:        {len(all_commits)}")
print(f"Commits na linha principal:          {len(main_line)}")
print(f"Commits só dentro de branches de PR: {only_in_branches} "
      f"({100 * only_in_branches / len(all_commits):.1f}%)\n")

# ----------------------------------------------------------------------------
# Parte B: quanto tempo os commits dos PRs esperaram para entrar na linha principal
# ----------------------------------------------------------------------------
print("=== PARTE B: espera entre o commit no PR e a entrada na linha principal ===\n")

pr_commits = []  # (commit do PR, data dele, pais dele, merge que o trouxe, data do merge)
for merge_sha, merge_timestamp, parents in main_line:
    if len(parents) < 2:
        continue
    # Commits que o merge trouxe: estão no pai 2, mas não estavam no pai 1
    brought = parse_log(git("log", "--format=%H %ct %P", f"{parents[0]}..{parents[1]}"))
    for pr_sha, pr_timestamp, pr_parents in brought:
        pr_commits.append((pr_sha, pr_timestamp, pr_parents, merge_sha, merge_timestamp))

buckets = {"menos de 1 dia": 0, "1 a 7 dias": 0, "7 a 30 dias": 0, "30 a 90 dias": 0, "mais de 90 dias": 0}
for pr_sha, pr_timestamp, _, merge_sha, merge_timestamp in pr_commits:
    waited_days = (merge_timestamp - pr_timestamp) / SECONDS_PER_DAY
    if waited_days < 1:
        buckets["menos de 1 dia"] += 1
    elif waited_days < 7:
        buckets["1 a 7 dias"] += 1
    elif waited_days < 30:
        buckets["7 a 30 dias"] += 1
    elif waited_days < 90:
        buckets["30 a 90 dias"] += 1
    else:
        buckets["mais de 90 dias"] += 1

for label, count in buckets.items():
    print(f"    {label:<16} {count:>5} ({100 * count / len(pr_commits):.0f}%)")

pr_sha, pr_timestamp, _, merge_sha, merge_timestamp = max(pr_commits, key=lambda c: c[4] - c[1])
print(f"\nMaior espera: {(merge_timestamp - pr_timestamp) / SECONDS_PER_DAY:.0f} dias "
      f"(commit {pr_sha[:8]}, de {to_date(pr_timestamp):%Y-%m-%d}, "
      f"que só entrou em {to_date(merge_timestamp):%Y-%m-%d} pelo merge {merge_sha[:8]})\n")

# ----------------------------------------------------------------------------
# Parte C: o impacto nas janelas de 3 e 12 meses
# ----------------------------------------------------------------------------
print("=== PARTE C: arquivos de produção em cada janela, pelos dois caminhos ===\n")

anchor = to_date(main_line[0][1])
files_at_anchor = set(git("ls-tree", "-r", "--name-only", "HEAD").splitlines())
files_by_commit = {}  # guarda o resultado de cada diff para não calcular duas vezes


def production_changes(parent, sha):
    """Arquivos de produção (presentes na âncora) alterados entre o pai e o commit."""
    if sha not in files_by_commit:
        changed = set()
        for line in git("diff", "--name-status", "-M", parent, sha).splitlines():
            path = line.split("\t")[-1]
            if is_production(path) and path in files_at_anchor:
                changed.add(path)
        files_by_commit[sha] = changed
    return files_by_commit[sha]


for months in (3, 12):
    cutoff = subtract_months(anchor, months)

    # Caminho do plano: só a linha principal, com a data em que cada mudança entrou nela
    main_line_window = set()
    for sha, timestamp, parents in main_line:
        if parents and cutoff <= to_date(timestamp) <= anchor:
            main_line_window |= production_changes(parents[0], sha)

    # Caminho ingênuo: todos os commits comuns, cada um com a sua própria data
    all_commits_window = set()
    for sha, timestamp, parents in all_commits:
        if len(parents) == 1 and cutoff <= to_date(timestamp) <= anchor:
            all_commits_window |= production_changes(parents[0], sha)

    # Commits de PR feitos antes do corte que só entraram na linha principal depois dele
    crossing = [
        commit for commit in pr_commits
        if to_date(commit[1]) < cutoff <= to_date(commit[4]) <= anchor
    ]

    print(f"Janela de {months} meses (de {cutoff:%Y-%m-%d} até {anchor:%Y-%m-%d})")
    print(f"    commits de PR feitos antes do corte, que entraram na linha principal depois: {len(crossing)}")
    for pr_sha, pr_timestamp, pr_parents, merge_sha, merge_timestamp in crossing:
        print(f"        {pr_sha[:8]}: feito em {to_date(pr_timestamp):%Y-%m-%d}, "
              f"entrou em {to_date(merge_timestamp):%Y-%m-%d} pelo merge {merge_sha[:8]}")
        for path in sorted(production_changes(pr_parents[0], pr_sha)):
            if path in all_commits_window:
                situation = "entra mesmo assim: outro commit alterou esse arquivo dentro da janela"
            else:
                situation = "ficaria de fora pelo caminho ingênuo"
            print(f"            {path} -> {situation}")

    missing = sorted(main_line_window - all_commits_window)
    extra = sorted(all_commits_window - main_line_window)
    print(f"    arquivos de produção pelo caminho do plano:  {len(main_line_window)}")
    print(f"    arquivos de produção pelo caminho ingênuo:   {len(all_commits_window)}")
    print(f"    diferença: {len(missing)} a menos {missing} e {len(extra)} a mais {extra}\n")
