"""Two Boats, a small co-op game made with Pygame: carry a net between two boats, and catch ten fish together.

Red uses W and S, blue the arrow keys. A fish is caught only if it swims into the net, which tears when the
boats are too far apart.
"""

from __future__ import annotations

import random

import pygame

WIDTH, HEIGHT = 480, 320
GOAL, SECONDS, LONGEST_NET = 10, 60, 130
SEA, NET, FISH, WHITE = (18, 62, 92), (230, 230, 210), (255, 170, 90), (245, 245, 250)
COLOURS = {"red": (220, 70, 70), "blue": (90, 140, 255)}
SMOOTH = True
KEYS = {"red": (pygame.K_w, pygame.K_s), "blue": (pygame.K_UP, pygame.K_DOWN)}
PLACES = {"red": 90, "blue": 130}


class TwoBoats:
    def __init__(self) -> None:
        self.boats = {"red": 120.0, "blue": 200.0}
        self.fish: list[list[float]] = []
        self.caught, self.left, self.next_fish = 0, float(SECONDS), 0.0
        self.torn = False

    @property
    def status(self) -> str:
        return "won" if self.caught >= GOAL else "lost" if self.torn or self.left <= 0 else "playing"

    def step(self, seconds: float, moves: dict[str, int]) -> None:
        if self.status != "playing":
            return
        self.left -= seconds
        for name, move in moves.items():
            self.boats[name] = min(HEIGHT - 20, max(50, self.boats[name] + move * 160 * seconds))
        top, bottom = sorted(self.boats.values())
        self.torn = bottom - top > LONGEST_NET
        self.next_fish -= seconds
        if self.next_fish <= 0:
            self.fish.append([WIDTH, random.uniform(60, HEIGHT - 30)])
            self.next_fish = 1.6
        for fish in list(self.fish):
            fish[0] -= 110 * seconds
            in_net = fish[0] < PLACES["blue"] and top - 5 <= fish[1] <= bottom + 5
            self.caught += in_net
            if in_net or fish[0] < 0:
                self.fish.remove(fish)

    def draw(self, screen: pygame.Surface, font: pygame.font.Font) -> None:
        screen.fill(SEA)
        ends = [(PLACES[name], y) for name, y in self.boats.items()]
        pygame.draw.line(screen, NET, ends[0], ends[1], 3)
        for colour, end in zip(COLOURS.values(), ends, strict=True):
            pygame.draw.rect(screen, colour, (end[0] - 16, end[1] - 8, 32, 16), border_radius=6)
        for x, y in self.fish:
            pygame.draw.ellipse(screen, FISH, (x - 9, y - 5, 18, 10))
        news = {"won": "What a catch!", "lost": "The net tore." if self.torn else "Too late."}
        words = (
            f"Fish {self.caught} of {GOAL}   {max(0, self.left):.0f} seconds   {news.get(self.status, '')}"
        )
        screen.blit(font.render(words, SMOOTH, WHITE), (12, 10))

    def tell(self, me: str) -> dict[str, object]:
        other = next(name for name in self.boats if name != me)
        fish = "; ".join(f"x={x:.0f} y={y:.0f}" for x, y in self.fish) or "none"
        text = f"Your boat is at y={self.boats[me]:.0f}, {other}'s at y={self.boats[other]:.0f}. "
        text += f"Caught {self.caught} of {GOAL}, {max(0, self.left):.0f} seconds left. Fish: {fish}"
        return {"text": text, "status": self.status}


def main() -> None:
    pygame.init()
    pygame.display.set_caption("Two Boats")
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    font, clock = pygame.font.Font(None, 24), pygame.time.Clock()
    game = TwoBoats()

    def start_again() -> None:
        nonlocal game
        game = TwoBoats()

    try:
        import playtester_pygame
    except ImportError:
        pass
    else:
        names = {"red": ("w", "s"), "blue": ("up", "down")}
        playtester_pygame.connect(
            about=f"Catch {GOAL} fish in {SECONDS} seconds with the net between your two boats. Fish swim "
            f"to the left. The net tears if you are more than {LONGEST_NET} apart, so move together.",
            reset=start_again,
            players={
                name: {
                    "observe": lambda name=name: game.tell(name),
                    "actions": [
                        {
                            "name": "up",
                            "description": "Row up for 0.3 seconds",
                            "press": [up],
                            "seconds": 0.3,
                        },
                        {
                            "name": "down",
                            "description": "Row down for 0.3 seconds",
                            "press": [down],
                            "seconds": 0.3,
                        },
                        {
                            "name": "rest",
                            "description": "Stay where you are for 0.3 seconds",
                            "press": [],
                            "seconds": 0.3,
                        },
                    ],
                }
                for name, (up, down) in names.items()
            },
        )

    while True:
        if any(event.type == pygame.QUIT for event in pygame.event.get()):
            return
        held = pygame.key.get_pressed()
        game.step(clock.get_time() / 1000, {name: held[down] - held[up] for name, (up, down) in KEYS.items()})
        game.draw(screen, font)
        pygame.display.flip()
        clock.tick(60)


if __name__ == "__main__":
    main()
