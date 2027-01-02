# Local model workflow

Ollama can act as a local code worker while the coordinator selects files, reviews proposals, applies approved changes, and runs tests. The worker has no direct write or command-execution access through this script.

## Setup

Install Ollama, then keep `disable_ollama_cloud` set to `true` in `~/.ollama/server.json`. Restart the server after changing it. The default server address is `127.0.0.1:11434`. No account or API key is needed.

```powershell
ollama serve
```

If the desktop app already runs the server, leave it running instead of starting a second copy. Download the coding model once with `ollama pull qwen3-coder:30b`. The model uses about 19 GB of disk space. Long contexts can spill into system memory on GPUs with limited VRAM. `qwen2.5-coder:14b` is a smaller alternative if that happens. Check `ollama ps` during inference to see where the model is loaded.

## Request a proposal

```powershell
py -3 tools/Ask-LocalModel.py --task "Review the compatibility fix list and propose tests" --file launcher/adapter.py --file launcher/launcher.json
```

Add `--review-only` to request findings without a patch. Use a small selection of files for each request to keep the context focused.

The script contacts only the loopback Ollama API, requires an installed non-cloud model, and saves the proposal under `local-build/ollama-work`. Select only files relevant to the task. Review the proposed patch before applying it and run the repository tests afterward. Model output is untrusted and is never applied automatically.
