# Working in this dotfiles repository

## Repository layout

- Each top-level application directory is a GNU Stow package whose contents mirror paths under `$HOME`. Stowing `kitty` links `kitty/.config/kitty/kitty.conf` at `~/.config/kitty/kitty.conf`.
- `AGENTS.md`, `README.md`, and `.extras/` are repository metadata. Keep task-specific notes in `.extras/notes/` when documentation is requested. Edit the root `README.md` only if the user explicitly asks to edit that file.
- Keep credentials and other machine-private data out of this public repository. Use `$HOME` or XDG paths where the application supports them.

## Laptop and desktop

- The Fedora laptop uses GNOME, and the Fedora desktop uses Niri. Check the current session, installed tools, and live symlink targets before assuming a package or service is active. Work in the checkout for shared changes and check where an installed path points before editing it.
- The desktop's Niri setup combines the shared `niri` package with the `niri-desktop` overlay. Put desktop-specific bindings in `niri-desktop/.config/niri/binds.local.kdl`. Check the shared config, overlay, and any active generated includes such as `dms/binds.kdl` before assigning a shortcut. Validate the combined config when possible and say which active includes were unavailable.
- For changes to a script launched from a shortcut, check the installed script path, its config, and the tools available in the graphical session. Distinguish tests on the current machine from behavior that still needs a check on the other one.

## Stow changes

- Use the repository root as the Stow directory and `$HOME` as the target. From the repository root, preview package changes with `stow --simulate --verbose=2 -t "$HOME" -d "$PWD" PACKAGE` when updating an installed package or when paths may collide.
- Before removing or moving a tracked path from an installed package, unstow the old package while its files still exist. Document that the other machine should unstow the old package before pulling and stow the replacement after pulling. Stow needs the old package layout to clean up its links.
