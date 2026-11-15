# Coverage runs on AWS

Five repositories need more memory than the 7.6 GB batch machine: junit-framework,
spring-framework, spring-boot, spring-security and pandas. They run with the same flow on one EC2
machine, one at a time. The scripts here create the machine, prepare it with the layout of the
batch machine, and remove everything at the end.

| | |
|---|---|
| Machine | `m7i.4xlarge` (16 vCPU, 64 GiB), on demand, `us-east-2` (the only region the organization policy of the account allows) |
| System | Ubuntu 24.04, the release of the batch machine |
| Disk | 150 GB gp3, deleted with the machine |
| Access | SSH only, from the public address of the local machine, alias `tcc-aws` |
| Container memory | `TCC_CONTAINER_MEMORY=48g` (the default of 5g fits the batch machine) |

The account must be on the paid plan: an account on the free plan launches only the free-tier
types (at most 2 vCPU and 8 GiB, no more than the batch machine), and `run-instances` refuses the
others with `InvalidParameterCombination`. The organization policy of the account denies EC2 in
every region but `us-east-2`.

## Sequence

All commands start at the root of the repository on the local machine.

1. `aws login` once, then create the machine:

   ```sh
   sh tools/coverage-batch/aws/provision.sh
   ```

2. Prepare it, send the branch and install the package:

   ```sh
   ssh tcc-aws 'sh -s system' < tools/coverage-batch/aws/setup-host.sh
   git remote add aws tcc-aws:Repositories/TCC-C18
   git push aws feat/coverage-batch
   ssh tcc-aws 'sh -s python' < tools/coverage-batch/aws/setup-host.sh
   ssh tcc-aws "git -C Repositories/TCC-C18 config user.name '$(git config user.name)' &&
                git -C Repositories/TCC-C18 config user.email '$(git config user.email)'"
   ```

3. Check the machine against a result already recorded: `run-flow.py commons-csv` must give the
   rows of `coverage-batch-windows.csv` in all five windows (1,349 of 1,356 lines in `full`),
   without `finish-repo.sh`, since its result is already saved. Any difference stops the AWS runs.

4. Run each repository inside `tmux`, so that a lost connection does not stop it, with the memory
   guard:

   ```sh
   ssh tcc-aws
   tmux new -s batch
   cd ~/Repositories/TCC-C18/tools/coverage-batch
   export TCC_CONTAINER_MEMORY=48g
   sg docker -c "../../../temporal-analysis-venv/bin/python run-flow.py <slug>" > ~/<slug>-run1.log 2>&1 &
   sh memory-guard.sh $! ~/<slug>-run1.log
   sh finish-repo.sh <slug>
   ```

   When the baseline fails on tests that fail in the isolated environment, `deselect.py <slug>`
   adds them to the profile and the flow runs again (at most two rounds), as in the batch.

   If `ssh tcc-aws` times out while the machine runs, the public address of the local machine
   changed: `sh tools/coverage-batch/aws/allow-ip.sh` opens SSH for the new one only.

5. Bring the commits and the archives back, and push from the local machine:

   ```sh
   git fetch aws feat/coverage-batch
   git merge --ff-only aws/feat/coverage-batch
   rsync -a tcc-aws:Repositories/pilot-repos/batch-raw/ ~/Repositories/pilot-repos/batch-raw/
   scp tcc-aws:Repositories/pilot-repos/host.txt ~/Repositories/pilot-repos/aws-host.txt
   ```

6. Remove the machine, its volume, the security group, the key pair and the alias:

   ```sh
   sh tools/coverage-batch/aws/teardown.sh
   git remote remove aws
   ```

## What changes and what does not

The coverage of a window does not depend on the machine: the image, the suite and the windows are
the same. The time does. The five conditions of one repository run on the same machine, so the
comparison of cost between its windows holds; the absolute times of these five are not comparable
with those of the repositories measured on the batch machine. The machine
(`~/Repositories/pilot-repos/host.txt`) and the container memory bound are recorded in the notes of
each repository. The 30 min limit of a suite is the same as in the batch.
