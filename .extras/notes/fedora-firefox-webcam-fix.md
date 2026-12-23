# Fedora / Firefox webcam fix

**Problem:** Zoom in Firefox shows the integrated ThinkPad T490 webcam as "Unrecognized camera1" and displays no video.

## Fix

1. Open `about:config` in Firefox.
2. Search for `media.webrtc.camera.allow-pipewire`.
3. Set it to `false` (use V4L2 instead of PipeWire for camera access).
4. Completely close and restart Firefox.

## Zoom pop-ups

If the Zoom test meeting does not open:

1. Open `about:preferences#privacy`.
2. Under Permissions, keep pop-up blocking enabled.
3. Add `https://zoom.us` as an allowed exception. If necessary, also allow the specific Zoom meeting hostname.

## Verify

Open https://zoom.us/test, allow camera and microphone access, and test both.

This fix worked on the ThinkPad T490 running Fedora Workstation on 2026-12-02. No Zoom desktop application or additional drivers were needed.

The Firefox setting can be left at `false`. To undo the workaround, reset it to its default in `about:config`.
