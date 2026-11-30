"""Prepare Reddit text and gallery media for regular backups."""

import filecmp
import os
import re
import stat
from pathlib import Path
from urllib.parse import urlsplit

import requests
from gallery_dl import config, text


CDN_TYPES = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "webp": "image/webp",
    "gif": "image/gif",
    "avif": "image/avif",
    "mp4": "video/mp4",
}
MEDIA_ID_ATTR = "user.reddit_media_id"
BODY_LINK = re.compile(
    r'\[[^\]\n]*\]\(\s*<?((?:[^()\s<>]+|\([^()\s<>]*\))+)'
    r'>?(?:\s+"[^"]*")?\s*\)'
    r'|<?((?:https?://|www\.)[^\s<>\[\]]+)>?'
    r'|(?<![\w.@/-])((?:[\w-]+\.)*(?:reddit\.com|redd\.it)(?:/[^\s<>\[\]]*)?)(?![\w./-])'
    r'|(?<![\w./-])(/?(?:r|u)/[\w-]+(?:/[^\s<>\[\]]*)?)',
    re.I | re.X,
)


def has_backup_body(body):
    body = (body or "").strip()
    if body.lower() in ("", "[deleted]", "[removed]"):
        return False
    if re.search(r"\w", BODY_LINK.sub("", body)):
        return True
    for match in BODY_LINK.finditer(body):
        address = match.group(1) or match.group(2) or match.group(3) or match.group(4)
        if address.lower().startswith(("www.", "reddit.com", "redd.it")):
            address = f"https://{address}"
        try:
            parsed = urlsplit(address)
            host = (parsed.hostname or "").rstrip(".")
        except ValueError:
            continue
        if parsed.scheme in ("http", "https", "") and host and not (
            host in ("reddit.com", "redd.it") or host.endswith((".reddit.com", ".redd.it"))
        ):
            return True
    return False


def cdn_url(session, media_id):
    if not re.fullmatch(r"[a-z0-9]+", media_id):
        return None
    for ext, mime in CDN_TYPES.items():
        url = f"https://i.redd.it/{media_id}.{ext}"
        try:
            with session.head(url, timeout=(4, 8)) as response:
                content_type = response.headers.get("Content-Type", "").partition(";")[0].lower()
                if response.status_code == 200 and content_type == mime:
                    return url
                if response.status_code not in (200, 404, 410):
                    return None
        except requests.RequestException:
            return None
    return None


def prepare_post(post):
    post["gl_save_body"] = has_backup_body(post.get("selftext"))
    if post.get("permalink"):
        # Child extractors receive shallow copies of the parent metadata.
        post["gl_external_count"] = [0]
    source = (post.get("crosspost_parent_list") or [post])[-1]
    url = source.get("url") or ""
    if url.startswith(("https://i.redd.it/", "https://preview.redd.it/")):
        return
    gallery = source.get("gallery_data")
    if not gallery or not gallery.get("items"):
        gallery_url = f"https://www.reddit.com/gallery/{source.get('id')}"
        if "gallery_data" in source or url.rstrip("/") == gallery_url:
            record_failure(post, "gallery media is unavailable")
        return

    if source.get("media_metadata") is None:
        source["media_metadata"] = {}
    metadata = source["media_metadata"]
    original_metadata = metadata.copy()
    missing = []
    slots = post["gl_gallery_slots"] = []
    old_slots = post["gl_gallery_old_slots"] = []
    with requests.Session() as session:
        for index, item in enumerate(gallery["items"], 1):
            media_id = item["media_id"]
            entry = original_metadata.get(media_id) or {}
            image = entry.get("s") or {}
            url = image.get("u") or image.get("gif") or image.get("mp4")
            if entry.get("status") == "valid" and url:
                old_slots.append(media_id)
            else:
                url = backed_up_url(post, index, media_id)
                if not url and not item.get("is_deleted"):
                    url = cdn_url(session, media_id)
                if url:
                    metadata[media_id] = {"status": "valid", "s": {"u": url}}
                else:
                    metadata[media_id] = {"status": entry.get("status") or "missing"}
            if url:
                slots.append((index, media_id, url.partition("?")[0].replace("/preview.", "/i.", 1)))
            else:
                missing.append(media_id)

    if missing:
        count = f"{len(missing)} of {len(gallery['items'])}"
        record_failure(post, f"{count} gallery items unavailable ({', '.join(missing)})")
    # An older partial backup might have compressed positions even if Reddit
    # now returns every source. Verify occupied, untagged slots in that case.
    post["gl_gallery_partial"] = any(
        not usable_file(gallery_path(post, index, mapped_extension(post, text.ext_from_url(url))))
        for index, _, url in slots
    )


def gallery_path(item, number, extension):
    path = item["_path"]
    filename = path.build_filename({**item, "gl_gallery_file_num": number, "extension": extension})
    return Path(path.realdirectory, filename)


def legacy_paths(item, position, media_id, extension):
    for number in (f"recovered_{position:02d}", f"{position:02d}_{media_id}"):
        yield gallery_path(item, number, extension)


def mapped_extension(item, extension):
    return item["_path"].extension_map(extension, extension)


def backed_up_url(post, position, media_id):
    if not re.fullmatch(r"[a-z0-9]+", media_id):
        return None
    for ext in CDN_TYPES:
        extension = mapped_extension(post, ext)
        target = gallery_path(post, position, extension)
        if tagged_for(target, media_id) or any(
            usable_file(path) for path in legacy_paths(post, position, media_id, extension)
        ):
            return f"https://i.redd.it/{media_id}.{ext}"
    return None


def usable_file(path):
    try:
        info = path.lstat()
    except OSError:
        return False
    return stat.S_ISREG(info.st_mode) and info.st_size > 0


def tagged_for(path, media_id):
    try:
        return usable_file(path) and os.getxattr(path, MEDIA_ID_ATTR) == media_id.encode()
    except OSError:
        return False


def tag_file(path, media_id):
    try:
        os.setxattr(path, MEDIA_ID_ATTR, media_id.encode(), follow_symlinks=False)
    except OSError:
        pass  # Some backup filesystems do not support extended attributes.


def matches_source(path, url):
    with requests.get(url, stream=True, timeout=(4, 8)) as response:
        response.raise_for_status()
        if response.status_code != 200:
            raise OSError(f"unexpected HTTP status {response.status_code}")
        with path.open("rb") as stream:
            for chunk in response.iter_content(1024 * 1024):
                if stream.read(len(chunk)) != chunk:
                    return False
            return not stream.read(1)


def move_backup(source, target):
    try:
        os.link(source, target, follow_symlinks=False)
    except FileExistsError:
        if target.is_symlink() or not target.samefile(source):
            raise
    source.unlink(missing_ok=True)


def name_gallery_item(item):
    item.pop("gl_gallery_file_num", None)
    item.pop("gl_gallery_media_id", None)
    slots = item.get("gl_gallery_slots")
    number = item.get("num") or 0
    if not slots or not 0 < number <= len(slots):
        return

    position, media_id, url = slots[number - 1]
    item["gl_gallery_file_num"] = position
    item["gl_gallery_media_id"] = media_id
    extension = item["extension"]
    target = gallery_path(item, position, extension)
    old_slots = item["gl_gallery_old_slots"]
    shifted = position <= len(old_slots) and old_slots[position - 1] != media_id
    try:
        legacy = next((path for path in legacy_paths(item, position, media_id, extension)
                       if usable_file(path)), None)
        uncertain = shifted or legacy or item["gl_gallery_partial"]
        if os.path.lexists(target) and (uncertain or not usable_file(target)) and not tagged_for(target, media_id):
            if target.is_symlink() or not target.is_file():
                raise OSError("numbered path is not a regular file")
            if legacy:
                matches = filecmp.cmp(target, legacy, shallow=False)
            else:
                matches = matches_source(target, url)
            if matches:
                tag_file(target, media_id)
                return
            # Older runs could shift valid images forward when a slot was
            # missing. Keep those bytes before filling the numbered slot.
            move_backup(target, target.with_name(f"{target.name}.previous"))
        if legacy and not os.path.lexists(target):
            move_backup(legacy, target)
            tag_file(target, media_id)
    except (OSError, requests.RequestException) as exc:
        record_failure(item, f"could not reconcile gallery slot {position:02d} ({media_id}): {exc}")


def remember_gallery_item(item):
    media_id = item.get("gl_gallery_media_id")
    if not media_id:
        return
    tag_file(item["_path"].realpath, media_id)


def name_external_item(item):
    parent = item.get("_parent")
    while parent and "gl_external_count" not in parent:
        parent = parent.get("_parent")
    if not parent:
        return

    counter = parent["gl_external_count"]
    counter[0] += 1
    item["gl_external_post"] = parent
    item["gl_external_num"] = counter[0] if counter[0] > 1 or item.get("num") == 1 else 0


def record_failure(post, reason):
    with open(config.get((), "gl-failed-posts"), "a", encoding="utf-8") as report:
        report.write(f"{reason} | https://www.reddit.com{post['permalink']}\n")
