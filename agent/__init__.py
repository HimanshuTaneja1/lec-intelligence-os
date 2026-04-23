"""LEC Intelligence OS — Agent Package"""
import sys
from loguru import logger

logger.remove()
logger.add(
    sys.stdout,
    format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}",
    colorize=False,
    serialize=False,
    level="INFO",
)


def log_node_event(
    node: str,
    session_id: str,
    duration_ms: float,
    tokens_in: int = 0,
    tokens_out: int = 0,
    cost_usd: float = 0.0,
) -> None:
    logger.info(
        f"node={node} session={session_id} dur={round(duration_ms, 2)}ms "
        f"tin={tokens_in} tout={tokens_out} cost=${round(cost_usd, 6)}"
    )