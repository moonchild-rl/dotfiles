# Exclude a folder from Nautilus searches

## Hide the folder from searches started in its parent

Add the folder's exact name to a `.hidden` file **in its parent directory**, one name per line. To skip `~/abc` when searching from Home, put the following line in `~/.hidden`.

```text
abc
```

Keep any existing lines in the file. With **Show Hidden Files** off, Nautilus hides `abc` in the Home listing and skips it during a direct recursive search from Home. Press `Ctrl+R` to refresh Home after editing `.hidden`. To search inside `abc`, open the path with `Ctrl+L` and then press `Ctrl+F`. [Nautilus search implementation](https://github.com/GNOME/nautilus/blob/main/src/nautilus-search-engine-simple.c#L1130)

## Exclude the folder from the GNOME index

Put an empty `.trackerignore` **inside the folder itself**, for example `~/abc/.trackerignore`. LocalSearch skips that folder and its descendants. Nautilus can use the LocalSearch index under Niri, so this still applies without GNOME Shell. `.nomedia` has the same effect on LocalSearch and can also affect Android media scanning. Keep an existing `.trackerignore` if it already does what you need. [LocalSearch indexed data](https://gnome.pages.gitlab.gnome.org/localsearch/indexed-data.html) · [GNOME’s marker documentation](https://mail.gnome.org/archives/commits-list/2020-April/msg13775.html)

DMS Spotlight uses Dux Search, which has its own `exclude_dirs` setting in `~/.config/dsearch/config.toml`.
