To open the DMS power menu directly, run `dms ipc call powermenu toggle`.

## Calculator

The installed launcher plugin is [Calculator by Bruno Cesar Rocha](https://github.com/rochacbruno/DankCalculator). To install it again, open DMS Settings with `Mod+,`, go to **Plugins → Browse**, show third-party plugins, and install **Calculator**. Then enable it on the Plugins page. In the terminal, run `dms plugins install calculator` followed by `dms ipc call plugins enable calculator`.

Press `Mod+Space` and type `= 2 + 2`. Enter copies the result. The default engine handles ordinary arithmetic. For conversions, install Fedora's `qalculate` package and select **Qalc** in the plugin settings.

## File search

The `dms` Stow package manages `~/.config/dsearch/config.toml`. Before starting dsearch, add the folder's exact name to the existing `exclude_dirs` array in the home `[[index_paths]]` block. `merge_default_exclude_dirs = true` also applies the built-in exclusions. A name match applies at any depth under that index root. 

```sh
systemctl --user enable --now dsearch
dsearch index status
```

Dsearch starts building automatically on an empty index. If the status says `reindexing`, let it finish. `dsearch index generate` starts a manual rebuild and returns `index operation already in progress` if the initial scan is still running.

After changing exclusions on a running setup, restart `dsearch` with `systemctl --user restart dsearch`. When no rebuild is running, use `dsearch index generate` to rebuild from the updated config. Use `dsearch index check "/path/to/an/excluded/file"` to verify the result.

Both **Include files in All tab** and **Include folders in All tab** are enabled under **DMS Settings → Launcher → Search**. Spotlight's **All** tab now searches for files and folders as you type. 

## Order launcher results

Open DMS Settings with `Mod+,` and go to **Launcher → Plugin visibility**. Drag the rows into the order you want them to appear in Spotlight's **All** tab. For example, drag **Folders** above **Files** to see a folder like `Documents` before the file matches. The switches beside the rows control which sections can appear in **All** without a trigger prefix.

DMS saves the order as `launcherPluginOrder` in the stowed `dms/.config/dms/settings.json`. The current setting puts **Folders** ahead of **Files**. While searching in Spotlight, press `Ctrl+N` to jump to the next results section or `Ctrl+P` to go back.
