"""
ai-provider-router — Multi-provider AI API Router

A lightweight Python library for managing multiple AI API providers
with automatic fallback, health checking, and load balancing.

Usage:
    from router import ProviderRouter

    router = ProviderRouter("config.yaml")
    provider = router.next()
    response = provider.chat("Hello, world!")
"""

import yaml
import time
import threading
from dataclasses import dataclass, field
from typing import Optional
from pathlib import Path


@dataclass
class Provider:
    """A single AI API provider configuration."""

    name: str
    base_url: str
    api_key: str = ""
    default_model: str = "gpt-3.5-turbo"
    api_mode: str = "chat_completions"
    priority: int = 0
    max_retries: int = 3
    timeout: float = 30.0

    # Runtime state
    healthy: bool = True
    fail_count: int = 0
    last_checked: float = 0.0
    consecutive_failures: int = 0
    cooldown_until: float = 0.0


@dataclass
class RouterConfig:
    """Overall router configuration."""

    default_model: str = "gpt-3.5-turbo"
    health_check_interval: int = 60
    cooldown_seconds: int = 300
    max_consecutive_failures: int = 3
    failover_strategy: str = "sequential"  # sequential | round_robin | priority


class ProviderRouter:
    """
    Multi-provider AI API router.

    Manages a pool of AI API providers, automatically falling back
    when a provider fails, and performing periodic health checks.

    Example:
        router = ProviderRouter("config.yaml")
        provider = router.get_provider()
        # Use provider.base_url / provider.api_key to make your API call
        router.report_success(provider)
    """

    def __init__(self, config_path: str | Path):
        self.config_path = Path(config_path)
        self.config: RouterConfig = RouterConfig()
        self.providers: list[Provider] = []
        self._index: int = 0
        self._lock = threading.Lock()
        self._load_config()

    def _load_config(self) -> None:
        """Load configuration from YAML file."""
        with open(self.config_path) as f:
            raw = yaml.safe_load(f)

        rc = raw.get("router", {})
        self.config = RouterConfig(
            default_model=rc.get("default_model", "gpt-3.5-turbo"),
            health_check_interval=rc.get("health_check_interval", 60),
            cooldown_seconds=rc.get("cooldown_seconds", 300),
            max_consecutive_failures=rc.get("max_consecutive_failures", 3),
            failover_strategy=rc.get("failover_strategy", "sequential"),
        )

        providers_raw = raw.get("providers", [])
        self.providers = []
        for i, p in enumerate(providers_raw):
            provider = Provider(
                name=p["name"],
                base_url=p["base_url"],
                api_key=p.get("api_key", ""),
                default_model=p.get("default_model", self.config.default_model),
                api_mode=p.get("api_mode", "chat_completions"),
                priority=p.get("priority", i),
                max_retries=p.get("max_retries", 3),
                timeout=p.get("timeout", 30.0),
            )
            self.providers.append(provider)

        # Sort by priority
        self.providers.sort(key=lambda x: x.priority)

    # ─── Provider Selection ───────────────────────────────────────

    def get_provider(self) -> Provider | None:
        """Get the next available healthy provider."""
        with self._lock:
            return self._select_provider()

    def _select_provider(self) -> Provider | None:
        """Internal provider selection based on strategy."""
        now = time.time()

        # Reset cooldown if expired
        for p in self.providers:
            if not p.healthy and p.cooldown_until > 0 and now >= p.cooldown_until:
                p.healthy = True
                p.cooldown_until = 0

        healthy = [p for p in self.providers if p.healthy]

        if not healthy:
            return None  # All providers exhausted

        strategy = self.config.failover_strategy

        if strategy == "round_robin":
            provider = healthy[self._index % len(healthy)]
            self._index += 1
            return provider

        elif strategy == "priority":
            return healthy[0]  # Already sorted by priority

        else:  # sequential (default)
            return healthy[0]

    # ─── Health Reporting ─────────────────────────────────────────

    def report_success(self, provider: Provider) -> None:
        """Report a successful API call to reset failure counters."""
        with self._lock:
            provider.consecutive_failures = 0
            provider.healthy = True
            provider.last_checked = time.time()

    def report_failure(self, provider: Provider) -> None:
        """
        Report a failed API call.

        After max_consecutive_failures, the provider is marked unhealthy
        and put into cooldown.
        """
        with self._lock:
            provider.fail_count += 1
            provider.consecutive_failures += 1

            if provider.consecutive_failures >= self.config.max_consecutive_failures:
                provider.healthy = False
                provider.cooldown_until = time.time() + self.config.cooldown_seconds

    # ─── Health Check ─────────────────────────────────────────────

    def health_check(self, provider: Provider) -> bool:
        """
        Perform a quick health check on a provider.
        Returns True if the provider endpoint is reachable.
        """
        import urllib.request
        import urllib.error

        try:
            url = provider.base_url.rstrip("/") + "/models"
            req = urllib.request.Request(url)
            if provider.api_key:
                req.add_header("Authorization", f"Bearer {provider.api_key}")
            urllib.request.urlopen(req, timeout=5)
            provider.healthy = True
            provider.consecutive_failures = 0
            provider.last_checked = time.time()
            return True
        except Exception:
            return False

    def check_all(self) -> dict[str, bool]:
        """Run health checks on all providers. Returns {name: healthy}."""
        results = {}
        for p in self.providers:
            results[p.name] = self.health_check(p)
        return results

    # ─── Status ───────────────────────────────────────────────────

    def status(self) -> list[dict]:
        """Return status summary for all providers."""
        return [
            {
                "name": p.name,
                "healthy": p.healthy,
                "fail_count": p.fail_count,
                "consecutive_failures": p.consecutive_failures,
                "base_url": p.base_url,
                "default_model": p.default_model,
                "priority": p.priority,
            }
            for p in self.providers
        ]

    def __repr__(self) -> str:
        active = sum(1 for p in self.providers if p.healthy)
        return f"ProviderRouter(providers={len(self.providers)}, healthy={active})"
