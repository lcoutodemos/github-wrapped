# Preparing the story

`story.json` holds everything the film shows. Build it in the working directory, never inside the skill. Keep it, the exports and the indexes in `private/`.

## From GitHub

Use an existing authenticated GitHub CLI session with `--paginate` and `--slurp` support. Set the shell variables to the account and to inclusive ISO dates within one calendar year. Never put a token in the story or the conversation.

```sh
python3 -B "$SKILL/scripts/collect.py" --account "$ACCOUNT" --from "$START" --to "$END" --out private/story.json
```

- The account must match the signed-in user.
- The calendar and its four levels come from GitHub's contribution collection.
- Pull requests opened come from GitHub search, which counts every pull request the session can see, including those in private repositories the token can read. The contribution calendar often leaves those out.
- The collector lists public, owned, non-fork repositories created by the cutoff, sorted by stars. Pass `--no-public` to skip them. Stars and forks are totals at the time of collection, so never describe them as this year's gains. Remove repositories the user did not work on and put the rest in the user's order.
- For commit hours, add one `--repo "/path/to/checkout"` per local repository and one `--email "$AUTHOR_EMAIL"` per address the user commits with. Commits are counted once per hash across all branches, at the hour and offset each commit recorded. The count covers only the checkouts given, so it differs from GitHub's contributions. Mention the time zones if the offsets vary.

If authentication, access or the date range fails, use an export instead or ask for the missing data. If there is no activity, check the account, the range and whether the user's profile shows private contributions.

## From an export, without GitHub

```sh
python3 -B "$SKILL/scripts/offline.py" --calendar export.csv --from "$START" --to "$END" --out private/story.json
```

- `--calendar` takes a CSV with `date` and `count` columns, or JSON with `date` and `contributionCount` (or `count`) fields at any depth, such as GitHub's GraphQL response.
- If every row carries GitHub's level (0 to 4, or names such as `FIRST_QUARTILE`), the levels are kept. If any row lacks one, the levels come from quartiles of the active days' counts, which is how GitHub shades its own graph. The script prints the bands. Tell the user the shading was derived and what the bands are.
- Every day in the range must be in the export. The script stops on gaps. Pass `--fill-missing` only if the user confirms the missing days had no activity.
- `--repo` and `--email` add commit hours from local repositories, the same way as the GitHub collector.

## Adding projects, clips and music

Edit `story.json` after it is built. Paths are relative to the story file or absolute. The example values below are placeholders. Never put them in a film.

```json
{
  "pulls": 120,
  "projects": [
    {"name": "Example", "stars": 12, "forks": 2, "clip": {"path": "demo.mp4", "start": 8.5, "x": 0.4, "y": 0.5}}
  ],
  "clips": [{"path": "action.mov", "start": 2}],
  "music": {"path": "score.wav", "start": 4.2, "fade": 1.3}
}
```

- `pulls` is the number of pull requests opened, if the user has it. Leave it out when unknown, and never fill a zero in for a missing value.
- `projects` takes at most four entries, which form the table. Use short, distinct names. Each optional `clip` must show that project's work. The table crops it to 8:5, so check that the action stays inside that crop. A row lasts about 3 seconds and the last one 4.7 seconds.
- `clips` feeds the square montage, at most 18 takes. The first three play large in front and the rest drift behind. Without this list, the project clips fill the montage. Use separate entries when the square and the wide crop need different start points. Each take plays 6.5 seconds from its start. A shorter take holds its last frame, so replace it if the hold shows. Source audio is dropped.
- `start` is seconds into the file. `x` and `y` place the crop between 0 (left or top) and 1 (right or bottom). The default is the centre.
- `music` is optional. Without it the film is silent. Run `--mode check` first to get the duration, then set `start` so the track's ending lands on the final year. `fade` is in seconds, from 0.1 to 5. The mix targets −14 LUFS with a −2 dBTP ceiling.

## The format itself

Each entry in `days` is `[date, count, level]`, with every date in the range in order. Level runs from 0 to 4, and only a zero count has level 0. The optional `contributions` must equal the sum of the counts. Optional `hours` is 24 nonnegative counts starting at midnight.

```json
{
  "from": "2024-02-28",
  "to": "2024-03-01",
  "days": [["2024-02-28", 0, 0], ["2024-02-29", 7, 3], ["2024-03-01", 2, 1]],
  "projects": []
}
```
