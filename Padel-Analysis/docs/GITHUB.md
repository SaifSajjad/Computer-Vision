# Upload to the existing Computer-Vision repository

No push, remote modification or commit has been made by this preparation task.
The workspace did not contain a Git checkout or remote URL, so these commands ask
for the exact existing repository URL rather than guessing an account or branch.

The prepared ZIP contains a top-level `Padel-Analysis/` directory and omits local
weights, video, environments and generated runs. Run the following PowerShell
commands from the original workspace (the directory containing `submission/`).
They clone the existing repository, preserve its history and add a new branch.

```powershell
$package = (Resolve-Path '.\submission\Padel-Analysis-GitHub.zip').Path
$repositoryUrl = Read-Host 'Paste the HTTPS clone URL of your existing Computer-Vision repository'
git clone $repositoryUrl Computer-Vision-upload
if ($LASTEXITCODE -ne 0) { throw 'Clone failed; stop here.' }
Set-Location Computer-Vision-upload
if (Test-Path -LiteralPath '.\Padel-Analysis') { throw 'Padel-Analysis already exists; compare it before replacing anything.' }
git switch -c submission/padel-analysis-2026-12-27
if ($LASTEXITCODE -ne 0) { throw 'Branch creation failed; stop here.' }
Expand-Archive -LiteralPath $package -DestinationPath .
git add -- Padel-Analysis
git diff --cached --check
git diff --cached --stat
git status --short
```

Inspect the staged changes and confirm the intended files. Nothing above pushes.
After approving the final version, commit and push the submission branch:

```powershell
git commit -m "Add Padel Analysis computer vision project"
if ($LASTEXITCODE -ne 0) { throw 'Commit failed; stop here.' }
git push -u origin HEAD
```

Open a pull request from this branch to the repository's existing default branch.
No force push, history rewrite, repository replacement or assumed `main` branch
is needed. If you already have a clone, work there instead after checking its
status; do not overwrite an existing `Padel-Analysis` folder without comparison.

`git add` respects the nested `.gitignore`. Do not force-add model/video assets,
the original environment, the academic report or generated output. The clean ZIP
is the upload artifact; the larger working copy contains ignored local test assets.
