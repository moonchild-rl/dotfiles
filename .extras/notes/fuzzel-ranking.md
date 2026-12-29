# Fuzzel app ranking

Fuzzel uses launch counts to rank apps when the search box is empty. Each launch through Fuzzel adds one to the app's count. Direct Niri shortcuts bypass Fuzzel's counter.

## Reset an app's rank

Open Fuzzel (with `Mod+D` or run `fuzzel`), highlight the app (for example, LibreWolf), and press `Shift+Delete` to clear its launch count. The app is still searchable, and launches through Fuzzel build its count again.

## Boost an app or adjust the order

Close Fuzzel before editing. The cache defaults to `~/.cache/fuzzel`. 

Each line is `desktop-file-id|count`. To put an app first, give its row a higher count than every other app. For example, `org.gnome.Nautilus.desktop|158` puts it above a runner-up at `157`. Save and reopen Fuzzel to see the new order. Counts keep changing with use.

## Copy the ranking to another device

Copy the cache file to the same cache location on the other device for a one-time sync. Close Fuzzel on both devices, and back up the destination cache if it already exists. Counts apply to matching desktop file IDs, so a different package of the same app may need its own row. Missing desktop entries won't appear in Fuzzel, and Fuzzel 1.14 drops their rows the next time it saves the cache.

Keep the live cache local after copying. Stowing it would write launch history into the dotfiles working tree, and continuous file sync can overwrite counts because Fuzzel rewrites the cache as a whole.
