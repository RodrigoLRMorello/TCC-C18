import argparse
import subprocess
import sys
from datetime import datetime, timezone

from pydriller import Repository

# Evita erro ao imprimir acentos ou emojis no terminal do Windows
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

parser = argparse.ArgumentParser(description="Experimento 3: commits de merge.")
parser.add_argument("repo", help="caminho do clone completo do tornado")
REPO_PATH = parser.parse_args().repo
MERGE_SHA = "7ed81566"  # "Merge pull request #3716", visto no experimento 1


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


def changed_files(parent, commit):
    """Arquivos que mudaram entre dois commits, como lista de (status, caminho)."""
    files = []
    for line in git("diff", "--name-status", "-M", parent, commit).splitlines():
        parts = line.split("\t")
        # Numa renomeação a linha é "R100 caminho_antigo caminho_novo": fica o novo
        files.append((parts[0], parts[-1]))
    return files


def is_production(path):
    """Código de produção do tornado: .py dentro de tornado/, fora de tornado/test/."""
    return (
        path.startswith("tornado/")
        and not path.startswith("tornado/test/")
        and path.endswith(".py")
    )


# ----------------------------------------------------------------------------
# Parte A: um merge visto pelo PyDriller e pelo Git
# ----------------------------------------------------------------------------
print(f"=== PARTE A: o merge {MERGE_SHA} ===\n")

full_sha = git("rev-parse", MERGE_SHA).strip()
commit = next(Repository(REPO_PATH, single=full_sha).traverse_commits())

print(f"Mensagem: {commit.msg.splitlines()[0]}")
print(f"Pai 1 (linha principal): {commit.parents[0][:8]}")
print(f"Pai 2 (branch do PR):    {commit.parents[1][:8]}\n")
print(f"PyDriller -> merge={commit.merge} | arquivos modificados: {len(commit.modified_files)}\n")

for label, parent in (("pai 1", commit.parents[0]), ("pai 2", commit.parents[1])):
    files = changed_files(parent, full_sha)
    print(f"Git -> diferença entre o {label} e o merge: {len(files)} arquivo(s)")
    for status, path in files:
        print(f"    {status:<5} {path}")
    print()

# ----------------------------------------------------------------------------
# Parte B: o impacto na janela de 12 meses
# ----------------------------------------------------------------------------
print("=== PARTE B: arquivos de produção alterados nos últimos 12 meses ===\n")

# Uma linha por commit da linha principal: hash, data do committer (Unix) e pais
first_parent_log = git("log", "--first-parent", "--format=%H %ct %P").splitlines()

anchor_date = datetime.fromtimestamp(int(first_parent_log[0].split()[1]), tz=timezone.utc)
cutoff = anchor_date.replace(year=anchor_date.year - 1)  # 12 meses antes da âncora
files_at_anchor = set(git("ls-tree", "-r", "--name-only", "HEAD").splitlines())

seen_correctly = set()      # commits comuns + merges comparados com o pai 1
seen_by_pydriller = set()   # só os commits comuns: nos merges o PyDriller não mostra nada
merges_in_window = []

for line in first_parent_log:
    sha, timestamp, *parents = line.split()
    date = datetime.fromtimestamp(int(timestamp), tz=timezone.utc)
    if date < cutoff or not parents:
        continue  # não interrompe o laço: as datas podem estar fora de ordem

    production_files = {
        path
        for _, path in changed_files(parents[0], sha)
        if is_production(path) and path in files_at_anchor
    }
    seen_correctly |= production_files

    if len(parents) > 1:
        merges_in_window.append(sha)
    else:
        seen_by_pydriller |= production_files

# Confirma com o próprio PyDriller que todos esses merges vêm sem arquivos
empty_merges = sum(
    1
    for merge in Repository(REPO_PATH, only_commits=merges_in_window).traverse_commits()
    if not merge.modified_files
)

missing = sorted(seen_correctly - seen_by_pydriller)

print(f"Âncora: {anchor_date:%Y-%m-%d} | corte de 12 meses: {cutoff:%Y-%m-%d}")
print(f"Merges na linha principal nesse período: {len(merges_in_window)}")
print(f"Merges em que o PyDriller mostrou 0 arquivos: {empty_merges}\n")
print("Arquivos de produção na janela de 12 meses:")
print(f"    olhando os merges pelo pai 1:     {len(seen_correctly)}")
print(f"    confiando só no PyDriller:        {len(seen_by_pydriller)}")
print(f"    perdidos se confiar no PyDriller: {len(missing)}\n")
for path in missing[:15]:
    print(f"    - {path}")
if len(missing) > 15:
    print(f"    ... e mais {len(missing) - 15}")
