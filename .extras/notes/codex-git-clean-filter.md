# Codex config: Git clean filter

The ChatGPT desktop app changes `conversationDetailMode` in `~/.codex/config.toml` when switching between ChatGPT and Codex:

- Codex: `STEPS_COMMANDS`
- ChatGPT: `STEPS_PROSE`

The config is managed by GNU Stow and tracked at `codex/.codex/config.toml` in `~/dotfiles`. Git should store `STEPS_COMMANDS` for either of these two modes, while preserving all other config changes. The filter does not modify the live file when staging or comparing it.

## Setup (once per clone / machine)

The repository's `.gitattributes` contains:

```gitattributes
# Normalize volatile Codex desktop settings.
codex/.codex/config.toml filter=codex-config
```

The attribute is tracked in Git, but the filter command is stored in the repository-local `~/dotfiles/.git/config` and is not synced through GitHub. After cloning the dotfiles on another machine, or on an existing clone that has not been configured, run:

```sh
cd ~/dotfiles

git config --local filter.codex-config.clean \
  "sed -E '/^[[:blank:]]*conversationDetailMode[[:blank:]]*=/s/\"STEPS_PROSE\"/\"STEPS_COMMANDS\"/'"
```

This command is safe to repeat. It requires `sed` (available on Fedora). It only replaces the quoted `STEPS_PROSE` value on matching assignment lines. No smudge filter is needed.

## Initial repository setup (once)

After adding `.gitattributes` and configuring the local filter, apply it to the existing tracked config:

```sh
git add .gitattributes
git add --renormalize codex/.codex/config.toml
git diff --cached
```

Review all staged changes before committing. `--renormalize` stages the whole tracked file, including other local config edits. If the canonical value was already committed, the config itself may not appear in the staged diff.

Commit `.gitattributes`, this note, and any intended config changes, then push as usual. On other machines with the updated repository, only the per-clone setup is normally needed; no new commit is required.

## Verification

```sh
git config --local --show-origin --get filter.codex-config.clean
git check-attr filter -- codex/.codex/config.toml
```

Compare the live file and the filtered version without modifying either:

```sh
grep conversationDetailMode codex/.codex/config.toml
git show HEAD:codex/.codex/config.toml | grep conversationDetailMode
```

The first command reports the live setting. The second reports the committed version. To test the clean filter itself against the current file, use:

```sh
git hash-object --path=codex/.codex/config.toml codex/.codex/config.toml
git rev-parse :codex/.codex/config.toml
```

If the only difference from the index is the desktop mode, the two hashes should match and `git diff -- codex/.codex/config.toml` should be empty.

`git status --short` may still report the file as modified because Git can detect changes in file metadata (including size) before comparing normalized contents. This was reproduced in a test repository with Git 2.47.3. Running `git add codex/.codex/config.toml` refreshes the index and stages only actual normalized content changes, so review any other edits before doing so. The filter keeps unwanted mode changes out of commits, but does not guarantee a permanently clean status display.

## Caveats

- Without the local filter definition, Git silently passes the file through unchanged by default. Remember to configure each clone.
- Git may restore `STEPS_COMMANDS` if checkout, pull or restore actually rewrites the config file. The filter is not a mechanism for preserving local state across such operations.
- If the application changes other values or formatting, those changes remain visible to Git.

## Disable locally

```sh
git config --local --unset filter.codex-config.clean
```

To remove the solution from the entire repository, also remove the corresponding `.gitattributes` entry, review and renormalize the config, and commit the change. Remove the local filter definition in each clone.

Reference: https://git-scm.com/docs/gitattributes
