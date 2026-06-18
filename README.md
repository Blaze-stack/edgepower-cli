# EdgePower CLI

Operator CLI for EdgePower Coordinator.

Use it to check coordinator health, create safe allowlisted jobs, inspect results, view audit events, and wait for workers to finish jobs.

## Quickstart

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .

edgepower-cli --url http://127.0.0.1:8000 health
edgepower-cli --url http://127.0.0.1:8000 create-job sha256 --payload data="hello edgepower"
edgepower-cli --url http://127.0.0.1:8000 events --limit 20
```

You can set the coordinator once:

```powershell
$env:EDGEPOWER_COORDINATOR_URL = "http://127.0.0.1:8000"
edgepower-cli health
```

## Commands

- `health`: read `GET /health`.
- `create-job`: create an allowlisted coordinator job.
- `job`: inspect one job by ID.
- `events`: list audit events.
- `wait`: poll a job until it finishes or times out.
- `register-node`: upsert a node record for demos or manual testing.

## Payload Values

Pass repeated `--payload key=value` flags. Values that look like JSON are parsed as JSON:

```powershell
edgepower-cli create-job echo --payload message="hello" --payload public=true
edgepower-cli create-job sleep --payload seconds=2
edgepower-cli create-job sha256 --payload data="hello"
```

The coordinator still enforces its own job allowlist. This CLI does not add arbitrary execution or shell commands.

## Safety Notes

`edgepower-cli` is an operator client. It never runs remote code, mines cryptocurrency, scans credentials, or executes shell commands. Workers decide which built-in job kinds they support and enforce local limits.
