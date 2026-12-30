# Codex config: Git clean filter

The ChatGPT desktop app changes `conversationDetailMode` in `~/.codex/config.toml` when switching between ChatGPT and Codex:

- Codex: `STEPS_COMMANDS`
- ChatGPT: `STEPS_PROSE`

The config is managed by GNU Stow and tracked at `codex/.codex/config.toml` in `~/dotfiles`. A Git clean filter can record either mode as `STEPS_COMMANDS` when Git stages the file. The app still sees the value in the working file.

## Use a clean filter

Add this rule to `.gitattributes` at the repository root and commit it.

```gitattributes
codex/.codex/config.toml filter=codex-config
```

From `~/dotfiles` on each machine, define the command in that clone’s Git config. Each clone needs this step because Git only shares the attribute rule.

```sh
git config --local filter.codex-config.clean \
  "sed -E '/^[[:blank:]]*conversationDetailMode[[:blank:]]*=/s/\"STEPS_PROSE\"/\"STEPS_COMMANDS\"/'"
```

To apply the filter to a file already tracked, run `git add --renormalize -- codex/.codex/config.toml`. Review the staged diff because this stages any other edits in that file too. A pull or checkout that rewrites the file can put the committed value back into the live config.

## App version fields

This example only normalizes `conversationDetailMode`. The browser helper’s `BROWSER_USE_CODEX_APP_VERSION` and `BROWSER_USE_CODEX_APP_BUILD_FLAVOR` values still pass through. You could extend a clean filter to omit those assignments if both machines can regenerate them before the browser helper needs them. A filter only for the detail mode has limited value if most of the churn comes from app updates.

## Remove the filter

1. On one machine, remove the `filter=codex-config` rule and its comment from `.gitattributes`. Commit and push that change. To keep the current committed `config.toml`, stage only the intended repository edits.
2. On the other machine, pull the removal commit. Keep its local filter configured until the pull finishes.
3. On both machines, run these commands from `~/dotfiles`.

```sh
git config --local --unset-all filter.codex-config.clean
git check-attr filter -- codex/.codex/config.toml
```

Skip the unset command if the clone never had the filter configured. The attribute check should report `filter: unspecified`. Any differences in the live mode or version fields will now show up as ordinary config edits. [Git attributes and filters](https://git-scm.com/docs/gitattributes#_filter)
