# GithubHeatmapWriter

Write text on your GitHub contribution graph with Python and GitHub CLI. Pick a year and a phrase. The writer fits pixel letters to the calendar, accounts for existing public contributions and publishes labeled, backdated empty commits to a dedicated public repository.

![HELLO WORLD in a 2020 contribution calendar, 49 weeks wide](docs/hello.svg)

[View the 2020 example on GitHub](https://github.com/haoxuw?tab=overview&from=2020-01-01&to=2020-12-31) · [How the example works](docs/tutorial.md) · [Contribution rules](https://docs.github.com/en/account-and-profile/reference/profile-contributions-reference)

## Try the demo without an account

Python 3.10+ and Git are required for installation from source. No runtime Python dependencies.

```sh
python -m pip install git+https://github.com/haoxuw/GithubHeatmapWriter.git@v1.0.0
heatmap demo 2020 "HELLO WORLD"
```

From a checkout, use `python -m heatmap` instead of `heatmap`. Demo uses an empty year offline. For real activity install [GitHub CLI](https://cli.github.com/), sign in to github.com and check the active identity with `gh auth status`.

```sh
heatmap preview 2020 "HELLO WORLD"
```

Preview is read-only. A # marks new pixels, @ marks reused activity and + marks other contributions. The grid shows intended strokes. GitHub determines final shades and may display anonymous private activity. The planner uses public contributions, estimates contrast and favors wide layouts with fewer distracting squares. The busiest years may still be difficult to read.

## Publish deliberately

Pick a year in which your account existed. The next commands create a public repository and change your public profile. Only use text you want to make public. Art is disclosed in commit messages. This activity is synthetic and should never be presented as work history.

```sh
heatmap init
heatmap write 2020 "HELLO WORLD"
heatmap verify 2020
```

Run init once on a new installation. It creates a new standalone public **GithubHeatmapWriter** in the signed-in personal account. Creation conflicts stop the command. Never fork this project to use as the canvas. The original author's installation is pinned in the distribution. Other installations keep a numeric ID receipt under `~/.github-heatmap-writer/`. Keep that receipt safe and restore it from backup on another machine. There is no adoption command, repo override or custom remote.

After setup the Python API is also available.

```python
from heatmap import changeHeatmap, previewHeatmap

previewHeatmap(2020, "HELLO WORLD")
changeHeatmap(2020, "HELLO WORLD")  # publishes
```

- **Replace** by writing another phrase for the same year. Identical requests are a no-op. Other years are reconstructed.
- **Remove** with `heatmap remove 2020`. This rewrites only the verified generated tail. GitHub may retain old counts. [Indexing and stale counts](https://docs.github.com/en/account-and-profile/how-tos/contribution-settings/troubleshooting-missing-contributions) can require a delay or help from GitHub.
- **Recover** by checking the public branch and running verify after an interrupted push. The remote is authoritative. If creation failed after the repository was created, inspect the account and receipt before doing anything else. No automated deletion or adoption occurs.
- **Verify** compares managed dates with repository contribution counts. Exit 2 means not yet confirmed. A successful check does not prove exact colors. Check your [GitHub noreply address](https://github.com/settings/emails) supports the ID-based format if attribution fails.

## Boundaries

Only completed UTC dates are drawn. The built-in font normalizes case and whitespace, supports printable ASCII plus ♥, ❤️ and ★, and rejects unsupported glyphs. Up to 13 normalized characters, subject to available width. At most 50 additions per day and 2,000 per drawing. Sparse years work best.

The tool runs Git in a fresh temporary directory, ignores inherited Git overrides and checks the active user, owner, numeric repository ID, name, visibility, default branch and remote. Replacement requires byte-for-byte reconstruction of every generated commit after the source base and a tip-specific Git lease. A changed source tree, intervening ordinary commit, or changed remote tip blocks replacement. A branch protection rule can also reject it. Never add unrelated work to a canvas. Maintainers should remove artwork before advancing the source branch, then draw it again. A rewrite can change art commit IDs in other years. Source commits stay intact.

The project draws on [GitTimeChanger](https://github.com/zamansheikh/git-time-changer) for placement ideas, [gh-backdate](https://github.com/fire17/gh-backdate) for font sizing concepts and [Activity Cheatmap](https://github.com/francoisgn/activity-cheatmap) for isolating artwork. The implementation and tests here are original.

## Development

Run `python -m unittest discover -s tests -v`. Tests use disposable Git histories and synthetic API responses. CI runs on Windows, Linux and macOS. [MIT license](LICENSE).
