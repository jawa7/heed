# heed installer (Windows) — clones (or updates) the skill into
# ~/.claude/skills/heed and bootstraps its local environment.
# Safe to re-run: updates in place instead of re-cloning.
#
#   irm https://raw.githubusercontent.com/jawa7/heed/main/install.ps1 | iex
#
# Override the install location by setting $env:HEED_HOME before piping in.
$ErrorActionPreference = "Stop"

$RepoUrl = "https://github.com/jawa7/heed"
$TargetDir = if ($env:HEED_HOME) { $env:HEED_HOME } else { Join-Path $HOME ".claude\skills\heed" }

function Info($msg) { Write-Host "==> $msg" -ForegroundColor Cyan }
function Warn($msg) { Write-Host "==> $msg" -ForegroundColor Yellow }

if (Test-Path (Join-Path $TargetDir ".git")) {
    Info "heed already installed at $TargetDir - updating"
    git -C $TargetDir pull --ff-only
}
elseif (Get-Command git -ErrorAction SilentlyContinue) {
    Info "Cloning heed into $TargetDir"
    New-Item -ItemType Directory -Force -Path (Split-Path $TargetDir) | Out-Null
    git clone --depth 1 $RepoUrl $TargetDir
}
else {
    Info "git not found - downloading a source archive instead"
    New-Item -ItemType Directory -Force -Path $TargetDir | Out-Null
    $zip = Join-Path $env:TEMP "heed-$([guid]::NewGuid().ToString('N')).zip"
    Invoke-WebRequest -Uri "$RepoUrl/archive/refs/heads/main.zip" -OutFile $zip
    $tmpExtract = Join-Path $env:TEMP "heed-extract-$([guid]::NewGuid().ToString('N'))"
    Expand-Archive -Path $zip -DestinationPath $tmpExtract -Force
    Copy-Item -Path (Join-Path $tmpExtract "heed-main\*") -Destination $TargetDir -Recurse -Force
    Remove-Item $zip, $tmpExtract -Recurse -Force
}

$py = Get-Command python3 -ErrorAction SilentlyContinue
if (-not $py) { $py = Get-Command python -ErrorAction SilentlyContinue }

if (-not $py) {
    Warn "Python not found. Install Python (https://python.org/downloads), then:"
    Warn "  Claude Code: run /heed init"
    Warn "  Other agents: see $TargetDir\AGENTS.md"
    exit 0
}

Info "Setting up the local environment (first run installs a few dependencies)..."
& $py.Source (Join-Path $TargetDir "scripts\heed.py") env-check

Info "Done."
Info "Claude Code: run /heed init"
Info "Other agents: see $TargetDir\AGENTS.md"
