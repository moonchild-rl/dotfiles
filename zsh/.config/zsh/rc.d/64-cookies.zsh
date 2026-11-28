# Download with cookies
_mozilla_install_default_profile() {
    local base="$1" profile
    [[ -r "$base/profiles.ini" ]] || return 1

    # Install sections store the default as a path relative to the profile root
    # or as an absolute path for a profile outside that root.
    profile=$(
        awk '
            /^\[Install[^]]*\]\r?$/ { in_install = 1; next }
            /^\[/ { in_install = 0 }
            in_install && /^Default=/ {
                sub(/^Default=/, "")
                sub(/\r$/, "")
                print
                exit
            }
        ' "$base/profiles.ini"
    )
    [[ -n "$profile" ]] || return 1
    [[ "$profile" == /* ]] || profile="$base/$profile"
    print -r -- "$profile"
}

_firefox_default_cookie_profile() {
    local base profile
    for base in "${XDG_CONFIG_HOME:-$HOME/.config}/mozilla/firefox" \
        "$HOME/.mozilla/firefox" \
        "$HOME/.var/app/org.mozilla.firefox/config/mozilla/firefox" \
        "$HOME/.var/app/org.mozilla.firefox/.mozilla/firefox" \
        "$HOME/snap/firefox/common/.mozilla/firefox"; do
        profile=$(_mozilla_install_default_profile "$base") || continue
        if [[ -r "$profile/cookies.sqlite" ]]; then
            print -r -- "$profile"
            return
        fi
    done
    return 1
}

# Find the dedicated Firefox .youtube profile used for yt-dlp cookies
_yt_firefox_profile() {
    local profile

    profile=$(find "$HOME/.mozilla/firefox" \
        -maxdepth 1 -type d -name '*.youtube' -print -quit 2>/dev/null)

    if [[ -z "$profile" ]]; then
        profile=$(find "$HOME/.var/app/org.mozilla.firefox/.mozilla/firefox" \
            -maxdepth 1 -type d -name '*.youtube' -print -quit 2>/dev/null)
    fi

    if [[ -z "$profile" ]]; then
        echo "Could not find Firefox .youtube profile" >&2
        return 1
    fi

    print -r -- "$profile"
}

# Download video using cookies from the dedicated Firefox YouTube profile (using ytq quality function)
ytc() {
    local profile
    profile=$(_yt_firefox_profile) || return
    ytq --cookies-from-browser "firefox:$profile" "$@"
}

# Download audio using cookies from the dedicated Firefox YouTube profile
ytac() {
    local profile
    profile=$(_yt_firefox_profile) || return
    yt-audio --cookies-from-browser "firefox:$profile" "$@"
}

# Run a downloader with fresh cookies from the default LibreWolf Flatpak profile.
#
# Usage:
#   lwc gallery-dl "URL"
#   lwc yt-dlp "URL"
#
# Additional downloader options work normally:
#   lwc gallery-dl -v "URL"
#   lwc yt-dlp -S "res:720" "URL"
#
# This reads LibreWolf's profiles.ini each time, so the random profile
# directory prefix does not need to be the same on every system.
#
# The downloader must support:
#   --cookies-from-browser "firefox:PROFILE_PATH"
#
# gallery-dl and yt-dlp both support this Firefox-profile syntax.
lwc() {
    local base="$HOME/.var/app/io.gitlab.librewolf-community/.librewolf"
    local ini="$base/profiles.ini"
    local profile cmd

    if [[ ! -f "$ini" ]]; then
        echo "Could not find LibreWolf profiles.ini: $ini" >&2
        return 1
    fi

    if ! profile=$(_mozilla_install_default_profile "$base"); then
        echo "Could not determine LibreWolf default profile from $ini" >&2
        return 1
    fi

    if [[ ! -d "$profile" ]]; then
        echo "LibreWolf profile directory does not exist: $profile" >&2
        return 1
    fi

    if (( $# == 0 )); then
        echo "Usage: lwc COMMAND [ARGS...]" >&2
        echo 'Example: lwc gallery-dl "URL"' >&2
        return 1
    fi

    cmd="$1"
    shift

    "$cmd" --cookies-from-browser "firefox:$profile" "$@"
}
