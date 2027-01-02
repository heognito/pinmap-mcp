# Contributing

[日本語](docs/ja/contributing.md)

How to change pinmap-mcp. For how it works, read [docs/architecture.md](docs/architecture.md).

## Setup

[uv](https://docs.astral.sh/uv/) manages the Python environment.

```sh
uv sync --group browser
uv run --group browser playwright install chromium   # Once, for the tests of the map page
```

Add packages with `uv add <name>`, or `uv add --dev <name>` for development. Do not use pip. Also add runtime dependencies to `dependencies` in [package.nix](package.nix).

## Checks

```sh
uv run ruff check
uv run ruff format --check
uv lock --check
uv run --group browser pytest
```

- The tests of the map page are skipped without Chromium. After a change to `map.html`, make sure that they ran. `CHROMIUM_PATH` selects another Chromium
- The tests do not use the internet. They use a small invented map ([tests/fake_osm.py](tests/fake_osm.py)), so look at real maps in a client as well
- With Nix, also run `nix flake check`. It builds the package, and tests the NixOS module in a virtual machine (this needs KVM)
- After a change in `packaging/`, run `makepkg -f` in `packaging/arch`. It builds the commit that is checked out, so commit first
- After a change in `packaging/linux`, build and test the packages as described in [Dockerfile](packaging/linux/Dockerfile) and [test.sh](packaging/linux/test.sh)
- Pushes and pull requests do not start these checks on GitHub. To run them there, choose "Run workflow" for "CI" in the "Actions" tab

## Branches

Do not commit to `main`. Create a branch from `main`, and merge it with a pull request. GitHub refuses direct pushes to `main`.

Names are `<type>/<content>`. The content is in lower snake_case and starts with a verb.

| Type | For | Example |
|---|---|---|
| `feature` | A new feature | `feature/add_note_field` |
| `fix` | A bug fix | `fix/hide_overlapped_notice` |
| `docs` | Documents only | `docs/explain_librechat_setup` |
| `update` | Changed behavior, dependencies or versions | `update/bump_leaflet` |
| `refac` | Cleanup with the same behavior | `refac/split_tile_layers` |
| `test` | Tests only | `test/cover_antimeridian` |

- One branch has one purpose
- Merge with "Create a merge commit", so that there is always a merge commit. Do not squash or rebase
- GitHub deletes its branch after the merge. Delete yours with `git branch -d <branch>` after you pull `main`

## Commits

Write in English, in the form of [.copilot-commit-message-instructions.md](.copilot-commit-message-instructions.md). One commit has one purpose, and the tests pass at every commit.

## Pull requests

Follow the [template](.github/PULL_REQUEST_TEMPLATE.md). If users will notice the change, add it to "Unreleased" at the top of [CHANGELOG.md](CHANGELOG.md). Create that section if it is missing.

## Writing rules

- **Code comments and everything the model reads are in English**: names and descriptions of tools and arguments, errors, and the `instructions` of the server. Keep them short and concrete, so that small models understand them
- **The text on the map page is in English and Japanese.** Both are in `TEXTS` in `map.html`
- **Documents are in English, with a Japanese translation.** Change both in the same branch. The English version is the original

| English | Japanese |
|---|---|
| `README.md` | `README.ja.md` |
| `docs/<name>.md` | `docs/ja/<name>.md` |
| `SECURITY.md`, `CONTRIBUTING.md` | `docs/ja/security.md`, `docs/ja/contributing.md` |
| `CHANGELOG.md`, `THIRD_PARTY_NOTICES.md` | `docs/ja/changelog.md`, `docs/ja/third-party-notices.md` |

- Links in Japanese documents go to Japanese pages (a test checks this)
- Never treat text from the model as HTML. Use `textContent`
- The map page loads nothing from outside except map images

## Versions

The project follows [Semantic Versioning](https://semver.org/). Changes to these are breaking:

- Names of tools, names and meaning of arguments, and which arguments are required
- The name and options of the command, and the keys and paths of the configuration file
- The options of the NixOS module, and the names of the systemd units
- The URI of the map page (`ui://pinmap-mcp/map.html`)

## Release

1. Create the branch `update/release_<version>`, for example `update/release_1_1_0`.
2. Run `uv version <version>`. It changes `pyproject.toml` and `uv.lock`. Set the same `pkgver` in `packaging/arch/PKGBUILD`, and `pkgrel=1`.
3. In `CHANGELOG.md` and its Japanese version, replace "Unreleased" with the version and the date, for example `1.1.0 - 2027-01-31`.
4. Run all [checks](#checks), and `uv build`.
5. Merge it into `main` with a pull request, then pull `main`.
6. To try the builds without a tag, choose "Run workflow" for "Release" in the "Actions" tab.
7. Tag it with `git tag -a v<version> -m "v<version>"`, and push the tag. [release.yml](.github/workflows/release.yml) runs all tests, builds the packages, and creates a draft of the release with links to them.
8. Open the draft in "Releases", add an introduction above the generated text if you like, check the files, and choose "Publish release". After that, the tag and the files cannot be changed, so fix mistakes with a new version.
9. [pypi.yml](.github/workflows/pypi.yml) then uploads the wheel of the release to PyPI. See in the "Actions" tab that it worked. After a failure, run the failed job again.
10. Update the [wiki](#wiki).

PyPI accepts uploads only from `pypi.yml` in the environment `pypi` of this repository, without a token (trusted publishing). To rename one of them, first change the publisher in the settings of the project on PyPI.

## Wiki

The wiki on GitHub is generated from the documents in this repository. Do not edit it on GitHub, because the next update overwrites it.

```sh
git clone https://github.com/heognito/pinmap-mcp.wiki.git ../pinmap-mcp.wiki
uv run python tools/build_wiki.py https://github.com/heognito/pinmap-mcp ../pinmap-mcp.wiki
cd ../pinmap-mcp.wiki && git add -A && git commit -m "docs: update the wiki" && git push
```

GitHub creates the wiki repository when the first page is saved, so save any page once in the "Wiki" tab before the first clone.

## Updating dependencies

| What | How |
|---|---|
| Leaflet | Copy `dist/leaflet.js`, `dist/leaflet.css` and `LICENSE` of the npm package `leaflet` over `src/pinmap_mcp/vendor/leaflet/`, unmodified. Change the version in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) |
| protomaps-leaflet | Copy `dist/protomaps-leaflet.js` of the npm package `protomaps-leaflet` over `src/pinmap_mcp/vendor/protomaps-leaflet/`, unmodified. The file contains other libraries, so check their licenses in `LICENSE.dependencies.txt` again. Change the version in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) |
| nixpkgs | Run `nix flake update`, then `uv lock --upgrade-package mcp==<version in nixpkgs>` to use the same version of `mcp` |
| Other Python packages | Run `uv lock --upgrade`, then set `mcp` back to the version in nixpkgs |
| Python in the .deb and npm packages | Every build takes the newest patch version that the pinned uv knows. Raise uv in `packaging/linux/Dockerfile` and in the workflows together. Release a new version when Python or a library fixes a vulnerability |
| GSI map server | Change `TILE_ORIGIN` in both `server.py` and `map.html`. Check the terms of use and the credit |
| Protomaps data | A new major version of the tile format needs changes in `store.py` and `tiles.py`, and a protomaps-leaflet that supports it |
