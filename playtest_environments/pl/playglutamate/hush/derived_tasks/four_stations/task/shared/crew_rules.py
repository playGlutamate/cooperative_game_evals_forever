"""What the live session and the verifier agree on: seats, message limit and the orders for a lost player."""

from __future__ import annotations

from hush.engine import Station
from hush.env import ORDERS, STATIONS

PLAYERS = len(STATIONS)
MESSAGE_LIMIT = 400
NAMES = {
    Station.SONAR: "Sonar",
    Station.CHART: "Chart",
    Station.ENGINE: "Engine",
    Station.HELM: "Helm",
}
# Given for a player who has stopped for good, so that nobody waits forever.
IDLE = {Station.SONAR: "listen", Station.CHART: "hold", Station.ENGINE: "silent", Station.HELM: "steer"}
# What a player may write as `order`. The helm writes a course instead.
CHOICES = {
    Station.SONAR: ("listen",),
    Station.CHART: ORDERS[Station.CHART],
    Station.ENGINE: ORDERS[Station.ENGINE],
}
