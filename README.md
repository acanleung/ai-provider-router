# AI Provider Router

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue)](https://python.org)

**A lightweight Python library for managing multiple AI API providers with automatic fallback, health checking, and load balancing.**

When you're building applications that depend on AI APIs, single-provider reliance is risky. Rate limits, outages, and quota exhaustion happen. This library gives you a simple, config-driven router that automatically fails over to backup providers — no code changes needed.

## Features

| Feature | Description |
|---------|------------|
| **Multi-provider** | Manage OpenAI, Kimi, Ollama, and any OpenAI-compatible endpoint |
| **Auto-fallback** | Automatically switches to the next healthy provider on failure |
| **Health checking** | Periodic endpoint health checks with configurable thresholds |
| **Cooldown** | Failed providers enter cooldown before being retried |
| **Load balancing** | Sequential, round-robin, and priority-based strategies |
| **Zero dependencies** | Only requires `pyyaml` (stdlib-compatible) |
| **Thread-safe** | Safe for concurrent use in multi-threaded apps |

## Quick Start

```bash
pip install pyyaml
```

```python
from router import ProviderRouter

# Load your config
router = ProviderRouter("config.yaml")

# Get the best available provider
provider = router.get_provider()
print(f"Using: {provider.name} → {provider.base_url}")

# After making your API call:
try:
    # ... your API call using provider.base_url / provider.api_key / provider.default_model
    router.report_success(provider)
except Exception:
    router.report_failure(provider)
```

## Configuration

See [config.example.yaml](config.example.yaml) — copy it to `config.yaml` and fill in your keys.

```yaml
router:
  failover_strategy: sequential    # sequential | round_robin | priority
  max_consecutive_failures: 3
  cooldown_seconds: 300

providers:
  - name: primary
    base_url: https://api.apifree.ai/v1
    api_key: ${APIFREE_API_KEY}
    default_model: skyclaw-v1
    priority: 0

  - name: fallback-kimi
    base_url: https://api.moonshot.cn/v1
    api_key: ${KIMI_API_KEY}
    default_model: moonshot-v1-8k
    priority: 10

  - name: fallback-ollama
    base_url: http://localhost:11434/v1
    api_key: ollama
    default_model: qwen2.5:7b
    priority: 20
```

## API

### `ProviderRouter(config_path)`

Main router class. Loads configuration and manages provider pool.

| Method | Returns | Description |
|--------|---------|-------------|
| `get_provider()` | `Provider \| None` | Returns next healthy provider, or None if all down |
| `report_success(p)` | — | Resets failure counters for a provider |
| `report_failure(p)` | — | Increments failure count; marks unhealthy after threshold |
| `check_all()` | `dict[str, bool]` | Health-checks all providers |
| `status()` | `list[dict]` | Returns status summary for all providers |

### `Provider` dataclass

| Field | Type | Description |
|-------|------|-------------|
| `name` | `str` | Provider identifier |
| `base_url` | `str` | API base URL |
| `api_key` | `str` | API key (or env var placeholder) |
| `default_model` | `str` | Default model name |
| `healthy` | `bool` | Current health status |
| `fail_count` | `int` | Total failures since start |

## Use Cases

- **AI Agent systems** — keep your agent running when the primary LLM provider goes down
- **Multi-model pipelines** — route requests to different providers based on priority or cost
- **API cost optimization** — use cheaper providers first, fall back to premium only when needed
- **Offline-first apps** — auto-fallback to local Ollama when cloud APIs are unreachable

## Roadmap

- [ ] Async support (asyncio)
- [ ] Rate-limit awareness with token bucket
- [ ] Prometheus metrics export
- [ ] Web dashboard for provider status
- [ ] Dynamic config reload

## License

MIT — see [LICENSE](LICENSE).
