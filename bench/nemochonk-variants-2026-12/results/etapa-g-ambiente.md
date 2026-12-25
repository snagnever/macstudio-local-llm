# Claude Code stage: environment notes

- Claude Code version: 2.1.357. Homebrew replaced 2.1.292 on 2026-12-23 at 19:53, during the campaign.
- `cc-cv2-r1-a` started at 20:57 and waited until 21:21. macOS held the first launch of the new binary until the user approved it.
- The wait is in `wall_s` (1437.0 s). Claude Code reports 38.8 s for the session itself (`duration_ms`).
- The session finished and its task passes. It was repeated on 2026-12-24 at 23:02, because its elapsed time is not valid: 39.4 s, task done. The first file is `cc-cv2-r1-a-first.json`.
- The other five `cv2` sessions did not wait: 23.2 to 27.2 s each.
- The repeat is the first session after a server start. It took longer than the other five, as in the first run (38.8 s of its own).
- The version was still 2.1.357 at the end of the campaign.
