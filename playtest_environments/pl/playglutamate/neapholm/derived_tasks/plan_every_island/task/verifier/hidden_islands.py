"""The hidden islands and the pass mark."""

# Drawn once with Python's `secrets`, before any program had planned for them.
# Too large to be found by trying seeds.
SEEDS = (
    3792369991935162484, 5050327590129206347, 6403161038221504780, 4877809452997933142,
    5405160572610176488, 5031764992303050003, 6812113939558308396, 2626638621787448117,
    6432204592238789278, 6119533755149383336, 3108294409337852697, 2802880203258153138,
)  # fmt: skip
SECONDS = 10.0  # for one island, with the start of Python
PEOPLE_NEEDED = 15.0  # on average. Never below the goal of one game: the replay of a pass must show a won one
FULL_REWARD = 30.0
MAX_ORDERS = 1200
