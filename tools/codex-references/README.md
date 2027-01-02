# Codex UI reference pilot

The Codex user hook adds selected text from shared Markdown and the installed Apple plugin. The [route definitions](ui.md) contain the patterns and section names. The [audit](AUDIT.md) records what was merged and what was measured.

## Setup

Run from the toolkit root on macOS with Python 3.10 or newer.

```sh
python3 -B tools/codex-references/audit.py
python3 -B -m unittest discover -s tools/codex-references
python3 -B tools/codex-references/install.py
```

Review the four commands ending in `hooks/reference-loader/resolver.py` under Codex `/hooks`. Codex skips unreviewed changes. Open a fresh thread after trust review. To disable the pilot, disable those four handlers. The installer appends groups without reordering existing handlers, leaves trust unchanged and refuses to replace different local copies.

## How to maintain it

- The installed files live in `$CODEX_HOME/hooks/reference-loader/` (default `~/.codex/hooks/reference-loader/`). Use the installed Markdown for local adjustments. The repository holds the distributable copy. Review differences before updating an existing setup.
- Routes use the fenced JSON in `ui.md`. Add an exact heading after the first hash in a reference. Omit the hash for a whole document. Supported roots are `shared` for the shared reference directory and `apple-dev` for the single installed plugin under the indie-toolkit cache. A missing or ambiguous version produces a visible diagnostic. The resolver does not load instructions from the working tree.
- `UserPromptSubmit` handles explicit design and review requests. `PostToolUse` checks Bash results against trusted UI text. The prompt matcher separates Han and Latin words and filters common nonvisual uses of design and layout. A heading alone does nothing. Reads mixed with Hook or instruction audits only supplement an active design topic. A matching long rule restores missing text. A complete read only adds the related sections. `PreToolUse` checks Swift additions and supplies edit and review guidance on the next request. It cannot change a patch already generated.
- `SessionStart` restores current topics after compaction or resume. A reset match stops future restoration. Context already sent remains in that thread until compacted. Unrecognized topic switches can leave prior guidance active.
- Session state under `$CODEX_HOME/cache/reference-loader/` contains a hashed session ID, timestamp, topics, reference names and fingerprints. No prompt, source code or shell response is saved there. Entries expire after 30 days of inactivity on the next matching event. A sent hash records emission, not proof that the model followed the text.
- Whole sections are bounded to 14,500 UTF-8 bytes per event including diagnostic space. Codex has a separate 5,000 approximate-token limit per handler. A missing or oversized section is reported and remains eligible for retry. No approval or execution decision is returned.
