import argparse
import sys
import time

from pydriller import ModificationType, Repository

# Evita erro ao imprimir acentos ou emojis das mensagens de commit no Windows
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

parser = argparse.ArgumentParser(description="Experimento 2: arquivos modificados por commit.")
parser.add_argument("repo", help="caminho do clone completo do tornado")
REPO_PATH = parser.parse_args().repo


def first_line(message):
    """Só a primeira linha da mensagem do commit."""
    lines = message.splitlines()
    return lines[0] if lines else ""


def describe(modified_file):
    """Uma linha com o que aconteceu com o arquivo no commit."""
    return (
        f"    {modified_file.change_type.name:<7} "
        f"old_path={modified_file.old_path}  "
        f"new_path={modified_file.new_path}  "
        f"(+{modified_file.added_lines} -{modified_file.deleted_lines})"
    )


# ----------------------------------------------------------------------------
# Parte A: arquivos modificados nos 5 commits comuns mais recentes
# ----------------------------------------------------------------------------
print("=== PARTE A: arquivos dos 5 commits comuns mais recentes ===\n")

shown = 0
for commit in Repository(REPO_PATH, order="reverse").traverse_commits():
    if commit.merge:
        continue  # no PyDriller, merges vêm sem arquivos: é o experimento 3
    print(f"{commit.hash[:8]}  {commit.committer_date:%Y-%m-%d}  {first_line(commit.msg)}")
    for modified_file in commit.modified_files:
        print(describe(modified_file))
    print()
    shown += 1
    if shown == 5:
        break

# ----------------------------------------------------------------------------
# Parte B: o ADD, o DELETE e o RENAME mais recentes do histórico
# ----------------------------------------------------------------------------
print("=== PARTE B: procurando o ADD, o DELETE e o RENAME mais recentes ===\n")

wanted = (ModificationType.ADD, ModificationType.DELETE, ModificationType.RENAME)
examples = {}  # tipo de mudança -> (commit, arquivo)
processed = 0
start = time.perf_counter()

for commit in Repository(REPO_PATH, order="reverse").traverse_commits():
    processed += 1
    if processed % 200 == 0:
        print(f"  ... {processed} commits analisados")

    for modified_file in commit.modified_files:
        change_type = modified_file.change_type
        if change_type in wanted and change_type not in examples:
            examples[change_type] = (commit, modified_file)

    if len(examples) == len(wanted):
        break  # já achou um exemplo de cada tipo

elapsed = time.perf_counter() - start
print(f"\n{processed} commits analisados em {elapsed:.1f} segundos\n")

for change_type in wanted:
    if change_type not in examples:
        print(f"{change_type.name}: nenhum encontrado\n")
        continue
    commit, modified_file = examples[change_type]
    print(f"{change_type.name} mais recente: commit {commit.hash[:8]} "
          f"({commit.committer_date:%Y-%m-%d}) {first_line(commit.msg)}")
    print(f"    old_path = {modified_file.old_path}")
    print(f"    new_path = {modified_file.new_path}\n")
