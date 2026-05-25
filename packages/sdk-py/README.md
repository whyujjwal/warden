# Warden Python SDK

Install:

```bash
cd packages/sdk-py && pip install -e .
```

Set `WARDEN_API_URL=http://localhost:8001` (default).

## Modules

| Module | Purpose |
|--------|---------|
| `warden_sdk.agent` | `WardenAgent` — session-scoped client with trace, guarded actions, memory, tasks |
| `warden_sdk.guard` | `@guard` decorator for single actions |
| `warden_sdk.task` | `@task`, `trigger()`, `batch_trigger()`, `trigger_and_wait()`, waitpoints |
| `warden_sdk.memory` | Memory context, retrieval eval, write requests |

## Governance

```python
from warden_sdk import WardenAgent

async with WardenAgent("billing-bot") as agent:
    result = await agent.guarded(
        "payment.send",
        payload={"amount": 5000},
        wait=True,
    )
    await agent.report(result.action_id, success=True)
```

## Tasks

```python
from warden_sdk import task, trigger, registry

@task("notify-vendor")
async def notify(payload: dict): ...

run = await trigger("payment-flow", payload={"amount": 5000})
```

Or via agent:

```python
async with WardenAgent("billing-bot") as agent:
    run = await agent.trigger_task("payment-flow", {"amount": 5000})
```

## Exceptions

- `WardenBlocked` — policy blocked the action
- `WardenDenied` — human denied approval
- `WardenPending` — awaiting approval (when `wait=False`)

See [root README](../../README.md#python-sdk) for full examples.
