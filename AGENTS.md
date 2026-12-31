# pinmap-mcp

Usage is in `README.md`, the design in `docs/architecture.md`, and the rules for development in `CONTRIBUTING.md`. **Read `CONTRIBUTING.md` before changing anything, and follow it.**

Most important:

- uv manages the Python environment. Add packages with `uv add`, run things with `uv run`, and never use pip
- Never commit to `main`. Branches are `<type>/<content>` in lower snake_case, merged through a pull request with a merge commit
- Read `.copilot-commit-message-instructions.md` before writing a commit message
- Push, tag and release only when the user asks for it
- Comments, documents and everything the model reads (tool descriptions, errors, `instructions`) are in English. The text on the map page is in English and Japanese (`TEXTS` in `map.html`)
- When usage or design changes, update `README.md`, `docs/`, their Japanese versions (`README.ja.md`, `docs/ja/`) and `CHANGELOG.md` in the same branch
