from opentelemetry import trace
from opentelemetry.trace import Tracer

TRACER_NAME = "copilot"


def get_tracer() -> Tracer:
    return trace.get_tracer(TRACER_NAME)


def estimated_cost_usd(
    prompt_tokens: int,
    completion_tokens: int,
    prompt_price_per_1k: float,
    completion_price_per_1k: float,
) -> float:
    return (
        prompt_tokens * prompt_price_per_1k + completion_tokens * completion_price_per_1k
    ) / 1000
