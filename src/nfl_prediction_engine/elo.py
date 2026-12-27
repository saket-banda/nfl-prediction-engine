"""Results-only Elo ratings on an explicitly scoped forecast history."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass

BASE_RATING = 1500.0
OFFSEASON_RETENTION = 2 / 3
HOME_ADVANTAGE = 50
SCALE = 400
K_GRID = (10, 20, 40)


@dataclass(frozen=True)
class Fixture:
    game_id: str
    season: int
    week: int
    kickoff_utc: str
    home: str
    away: str
    location: str

    def decisive_home_probability(self, ratings: dict[str, float]) -> float:
        home = ratings.get(self.home, BASE_RATING)
        away = ratings.get(self.away, BASE_RATING)
        advantage = HOME_ADVANTAGE if self.location == "Home" else 0
        return 1 / (1 + 10 ** (-(home + advantage - away) / SCALE))


def rebuild_ratings(
    history: Iterable[Fixture],
    season: int,
    score: Callable[[str], tuple[int, int]],
    k: int,
) -> dict[str, float]:
    """Replay eligible games in season and kickoff order for this slate."""
    ratings: dict[str, float] = {}
    current = None
    for game in sorted(history, key=lambda game: (game.season, game.kickoff_utc, game.game_id)):
        if current is not None and game.season != current:
            retention = OFFSEASON_RETENTION ** (game.season - current)
            ratings = {
                team: BASE_RATING + retention * (rating - BASE_RATING)
                for team, rating in ratings.items()
            }
        current = game.season
        home_score, away_score = score(game.game_id)
        if home_score == away_score:
            continue
        change = k * (int(home_score > away_score) - game.decisive_home_probability(ratings))
        ratings[game.home] = ratings.get(game.home, BASE_RATING) + change
        ratings[game.away] = ratings.get(game.away, BASE_RATING) - change
    if current is not None and current != season:
        retention = OFFSEASON_RETENTION ** (season - current)
        ratings = {
            team: BASE_RATING + retention * (rating - BASE_RATING)
            for team, rating in ratings.items()
        }
    return ratings
