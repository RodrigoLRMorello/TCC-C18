import argparse

from pydriller import Repository

parser = argparse.ArgumentParser(description="Experimento 1: data do autor x data do committer.")
parser.add_argument("repo", help="caminho do clone completo do tornado")
REPO_PATH = parser.parse_args().repo

commits = Repository(REPO_PATH, order="reverse").traverse_commits()
count_commit = 0
count_diff = 0

for index, commit in enumerate(commits):
    # print(f'Index: {index}  Hash:{commit.hash[:8]}  |  Data: {commit.committer_date}  |  Autor: {commit.author_date}  |  Parents: {len(commit.parents)}  |  Merge: {commit.merge}\n')
    count_commit += 1
    if commit.committer_date != commit.author_date:
        count_diff += 1

perct = (count_diff/count_commit)*100

print(f'Total: {count_diff}')
print(f'Percentual: {perct}')
