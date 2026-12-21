# GitHub Wrapped

A skill for Claude Code and Codex that turns your year on GitHub into a 46-second portrait video. Your agent collects your contribution data, picks the clips that show your work, and renders an MP4 you can post.

<p>
  <img src="docs/opening.gif" width="320" alt="The opening: the year drawn in contribution tiles folds into the calendar, then the busiest month and the activity chart">
  <img src="docs/projects.gif" width="320" alt="The project section: four public projects ranked by stars, each with its own card">
</p>

The example above is a made-up account. Download the [full example video](docs/example.mp4).

## What the video shows

1. Your year, drawn in contribution tiles, folds into your green contribution calendar while your active days and total contributions count up.
2. Your busiest month, with your busiest day picked out on its calendar.
3. Your busiest hour of the day, and how much of your work happened between 9 am and 6 pm compared with 10 pm and 4 am. This needs a local copy of your repositories. Without one, the chart shows your contributions by day of the week.
4. Pull requests opened.
5. A reel of your screen recordings, three large in front and up to fifteen smaller ones behind.
6. Up to four public projects with their stars and forks, each next to its own recording.
7. A thank-you for the stars and forks, and the next year drawn in tiles.

![Storyboard of the example film](docs/storyboard.png)

The video is 1080 × 1350 at 60 fps, the portrait size LinkedIn and Instagram show at full height.

## It fits your year

- **Only private work.** The project table ranks your four busiest months instead, and the film closes on your longest streak.
- **No recordings.** The reel uses cards for your busiest days, and projects without a recording get a card with their initial.
- **No music.** The video is silent. If you give it a track you have the rights to, it times the ending to the music and mixes it to −14 LUFS.
- **A new account.** If your first contribution came after March, the agent offers to start the film on that month, so the calendar has no empty months.

## Install

You need Python 3.10 or newer, [FFmpeg](https://ffmpeg.org), and the Python packages Pillow and NumPy. The [GitHub CLI](https://cli.github.com), signed in, lets the agent read your data directly. Without it, an exported contribution calendar works too.

```sh
git clone https://github.com/lcoutodemos/github-wrapped.git
```

For Claude Code:

```sh
cp -R github-wrapped/github-wrapped ~/.claude/skills/
```

For Codex:

```sh
cp -R github-wrapped/github-wrapped ~/.codex/skills/
```

## Use

Ask your agent:

> Use the github-wrapped skill to make my GitHub video for 2026. My screen recordings are in ~/Movies/demos.

The agent will:

1. Read your contribution calendar and pull requests through the GitHub CLI, or from an export you point it to.
2. Ask which local repositories and email addresses to read for your commit hours, which recordings to use, and whether you have music.
3. Index your recordings, look at each one, and choose the moment that shows the work. It checks every second it will use for notifications, account details and other private information, and leaves out anything unsafe.
4. Render a storyboard, a preview, and the final MP4 with a player page that jumps between sections.
5. Report the numbers it used, where they came from, and anything it left out.

Rendering takes about two minutes on a laptop.

## Privacy

Everything runs on your machine. The agent reads only the folders and accounts you name, keeps your data and recording indexes in a `private/` folder, and puts only the video and its player in `out/`. Nothing is uploaded.

## Licence

[Apache 2.0](LICENSE)
