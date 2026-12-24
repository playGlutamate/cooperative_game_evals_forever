"""Starfall, a small game made with Pygame: catch ten stars before three of them fall down.

`python starfall.py` plays it. The lines at the end of `main` tell `playtester` more than the picture shows.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

import pygame

WIDTH, HEIGHT = 480, 360
GOAL, LIVES = 10, 3
BASKET = 70
SKY, GOLD, WOOD, WHITE = (16, 20, 44), (255, 214, 90), (176, 116, 62), (240, 240, 250)


@dataclass
class Star:
    x: float
    y: float
    speed: float


@dataclass
class Starfall:
    basket: float = WIDTH / 2
    caught: int = 0
    missed: int = 0
    next_star: float = 0.5
    stars: list[Star] = field(default_factory=list)
    news: list[str] = field(default_factory=list)

    @property
    def status(self) -> str:
        return "won" if self.caught >= GOAL else "lost" if self.missed >= LIVES else "playing"

    def step(self, seconds: float, direction: int) -> None:
        if self.status != "playing":
            return
        self.basket = min(WIDTH - BASKET / 2, max(BASKET / 2, self.basket + direction * 300 * seconds))
        self.next_star -= seconds
        if self.next_star <= 0:
            self.stars.append(
                Star(random.uniform(20, WIDTH - 20), 0, random.uniform(90, 130) + 6 * self.caught)
            )
            self.next_star = 1.4
        for star in list(self.stars):
            star.y += star.speed * seconds
            if star.y > HEIGHT - 30:
                self.stars.remove(star)
                if abs(star.x - self.basket) < BASKET / 2 + 8:
                    self.caught += 1
                    self.news.append("You caught a star.")
                else:
                    self.missed += 1
                    self.news.append("A star fell down.")

    def draw(self, screen: pygame.Surface, font: pygame.font.Font) -> None:
        screen.fill(SKY)
        for star in self.stars:
            pygame.draw.circle(screen, GOLD, (star.x, star.y), 9)
        pygame.draw.rect(screen, WOOD, (self.basket - BASKET / 2, HEIGHT - 28, BASKET, 18), border_radius=5)
        words = {"won": "The sky is safe!", "lost": "Too many fell. R: again"}.get(self.status, "")
        line = f"Caught {self.caught} of {GOAL}   Missed {self.missed} of {LIVES}   {words}"
        screen.blit(font.render(line, antialias=True, color=WHITE), (12, 10))

    def tell(self) -> dict[str, object]:
        """What a player sees, in words."""
        places = [f"x={star.x:.0f} y={star.y:.0f}" for star in self.stars]
        news, self.news = self.news, []
        text = f"Caught {self.caught}, missed {self.missed}. Basket at x={self.basket:.0f}. "
        text += f"Stars: {'; '.join(places) or 'none'}"
        return {"text": text, "status": self.status, "events": news}


def main() -> None:
    pygame.init()
    pygame.display.set_caption("Starfall")
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    font = pygame.font.Font(None, 24)
    clock = pygame.time.Clock()
    game = Starfall()

    def start_again(seed: int | None = None) -> None:
        nonlocal game
        random.seed(seed)
        game = Starfall()

    try:
        import playtester_pygame
    except ImportError:
        pass
    else:
        playtester_pygame.connect(
            about=f"Catch {GOAL} stars before {LIVES} fall down. The arrow keys move the basket.",
            observe=lambda: game.tell(),  # noqa: PLW0108 - `game` is another one after a reset
            reset=start_again,
            actions=[
                {
                    "name": "left",
                    "description": "Move left for 0.2 seconds",
                    "press": ["left"],
                    "seconds": 0.2,
                },
                {
                    "name": "right",
                    "description": "Move right for 0.2 seconds",
                    "press": ["right"],
                    "seconds": 0.2,
                },
            ],
        )

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return
            if event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                start_again()
        keys = pygame.key.get_pressed()
        game.step(clock.get_time() / 1000, int(keys[pygame.K_RIGHT]) - int(keys[pygame.K_LEFT]))
        game.draw(screen, font)
        pygame.display.flip()
        clock.tick(60)


if __name__ == "__main__":
    main()
