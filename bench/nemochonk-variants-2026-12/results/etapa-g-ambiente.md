# Claude Code stage: environment notes

- Claude Code version: 2.1.357. Homebrew replaced 2.1.292 on 2026-12-23 at 19:53, during the campaign.
- `cc-cv2-r1-a` started at 20:57 and waited until 21:21. macOS held the first launch of the new binary until the user approved it.
- The wait is in `wall_s` (1437.0 s). Claude Code reports 38.8 s for the session itself (`duration_ms`).
- The session finished and its task passes. It is repeated after the queue, because its elapsed time is not valid.
- The other five `cv2` sessions did not wait: 23.2 to 27.2 s each.
