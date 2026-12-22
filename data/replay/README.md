# Recorded model replies

Recordings let the agent and model-call tests run without a model, in CI and on any laptop.
The demo runs live; nothing here is used by the app outside tests.

Each file is one model reply, filed by capability: `<capability>/<key>.json`. The key hashes the
capability, the prompt version, and the messages and tool schemas sent (ids left out), so a file
only ever answers the exact call it was recorded for. Tools are never recorded: they run for real.

| `LLM_MODE` | What happens |
|---|---|
| `live` | Azure OpenAI. The default, for the app and the demo |
| `record` | Azure OpenAI, and every reply is saved here |
| `replay` | Saved replies only; a call with no recording fails with "Record it with LLM_MODE=record" |

**Making recordings:** run the agent's golden-scenario tests once with `LLM_MODE=record` and Azure
credentials, read through the new files (they show the input and the reply), and commit the ones
you accept.

**After changing a prompt:** bump its prompt version, delete that capability's folder, and record
again. Old files stop matching the moment the prompt or its version changes, so a stale recording
can never pass a test by accident.
