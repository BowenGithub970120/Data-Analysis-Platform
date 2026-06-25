import os
import sys

sys.path.insert(0, os.path.abspath("."))

from backend.services.market_insight.registry import insight_registry


def main():
    insight_registry.autodiscover()
    models = insight_registry.list_models()
    for m in models:
        print(f"[{m.category}] {m.key}: {m.label}")


if __name__ == "__main__":
    main()
