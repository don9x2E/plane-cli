from __future__ import annotations

from dataclasses import dataclass

from plane_cli.plane.gateway import PlaneGateway, PlaneGatewayConfig, PlaneGatewayError
from plane_cli.plane.rate_limit import RateLimiter
from plane_cli.plane.rest_gateway import RestPlaneGateway
from plane_cli.plane.sdk_gateway import SdkPlaneGateway


@dataclass(frozen=True)
class GatewayConfig(PlaneGatewayConfig):
    host: str
    api_key: str
    workspace: str
    timeout_seconds: float = 30.0
    rate_limit_per_minute: int = 60


def create_gateway(config: PlaneGatewayConfig) -> PlaneGateway:
    limiter = RateLimiter(max_requests=60, window_seconds=60.0)
    try:
        return SdkPlaneGateway(config, rate_limiter=limiter)
    except PlaneGatewayError:
        return RestPlaneGateway(config, rate_limiter=limiter)
