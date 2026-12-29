# AI Video Editor

This folder is a video editor run by Claude Code. The user drops raw talking-head footage in `footage/` and says "edit this". You take it from raw recording to a finished 9:16 Reel with these skills:

| Skill | Job |
| --- | --- |
| `cut` | The tight spoken edit: best takes, zero dead air, no clipped words or half breaths |
| `style` | The style the user picked, layout modes (IN BIG, IN SMALL, OUT, FULL), exact placement, slow zooms |
| `captions` | Two to three word captions placed where they read best in each layout, on their own layer |
| `sound-effects` | A sound on every movement from the 45-sound bank plus the user's own sounds, one riser, audited on the final file |
| `motion-graphics` | Remotion graphics built from real logos and real screenshots (with `cinematic-camera`, `terminal-inserts` and `article-highlights`) |
| `hook-opening` | The first 3 seconds: big 3 to 5 word text instead of captions, one move, one pop, picture that matches the words |
| `music` | One licensed music bed after the hook, ducked under the voice, about -14 LUFS, audited |
| `cover` | The Reel cover: the hook text frame from the Reel itself, checked against the profile-grid crop, grid preview |

## The order

1. **Style** (`style`, step 0). Do this before the cut.
   - If `my-style.json` exists, use it and do not ask. Say so in one line, for example "Using your style: Split screen. Say change my style to pick again." (`my_style.py show` prints it.) Apply every saved change in it.
   - If not, open `examples/examples.html` in the user's browser (on a Mac, `open examples/examples.html`). Then ask ONE question with the AskUserQuestion tool, "Which style do you want?", options in this order, each with its one line:
     - **Clean and simple**: You full screen the whole video, tight cuts, captions, slow zooms and your opening words on screen. No motion graphics.
     - **Split screen**: You on the bottom half with what you're talking about on the top half, and you full screen in between.
     - **Full cinematic with motion graphics**: Motion graphics all the way through, with you switching between half screen, a small panel, full screen and off screen.
   - Save the pick: `.venv/bin/python .claude/skills/style/scripts/my_style.py save clean` (or `split`, `cinematic`).
   - Ask nothing else before the first edit. The only stops are the coverage table below and, if a take really is unclear, the take choice.
   - "Change my style" runs the question again.
2. **Cut** (`cut`). Transcribe, scan for mic dropouts, pick takes, cut tight, check joins and voice level. Show the cut first; if a take choice is unclear, show every take of that line and let the user pick.
3. **Coverage map** (`style`, step 1). Code every line IN BIG, IN SMALL, OUT, FULL or NONE, using only the modes the style allows. Show the full plan as a table, with what each line will look like on screen, then ask "Build this plan?" (AskUserQuestion: Yes, build it / Change a line), for every style. Nothing gets built before the yes.
4. **Graphics** (`motion-graphics`). Build the approved rows, hook first, real assets only, in the mode's exact area. Split screen builds the top half only. **Clean and simple: skip the motion graphics and tell the user you are skipping them.** In every style, build the hook text with `hook-opening` (3 to 5 words, replaces captions for the first 3 seconds, run `hook_check.py`).
5. **Place** (`style`). Speaker framing per mode, eye-line rule, zooms, graphics pinned to the spoken words, the ending.
6. **Captions** (`captions`). `make_captions.py` from the cut's word timings, rendered with `Captions.tsx`, checked with `check_captions.py`. Start them after the hook text ends.
7. **Sound** (`sound-effects`). Every movement, fit first, one riser, then the audit on the encoded file. If `sounds/` has the user's own files, add them to the bank first and use them where they fit.
8. **Music** (optional, `music`). Right after the sound effects. Only the user's own licensed tracks, from `music/`. `mix_music.py mix`, then `mix_music.py audit`. Two or three versions for them to pick from.
9. **Cover** (`cover`). Last, on the approved video. `make_cover.py` with the video and `hook.json`: it uses the frame where the hook text is fully on screen and checks the text survives the grid crop. Nothing is drawn on top. Show the cover and the grid preview.
10. **Final check.** `check_side_crop.py` passes, the sound audit passes, every caption check passes, then watch the encoded file at phone size.

If the user asks for the whole thing in one go, still show the coverage table for approval, then run every stage without stopping, log each decision and its reason in `edits/<video>/log.md`, and present everything in one review.

## Working rules

- **Work in `edits/<video name>/`.** Keep the raw footage untouched. Number every version (v1, v2, ...) and never overwrite one the user accepted.
- **When the user says something's off, change only that,** in one new version, and say exactly what changed. If they want it that way every time, save it with `my_style.py change "..."`. A note about a mumble or a loose cut means re-checking the whole video, not just that second.
- **Footage stays on this computer.** Transcribe locally. Never upload the user's video anywhere without being asked.
- **Automated checks are not listening or watching.** Say "checked by measurement" or "looked at the frames", and mark listening PENDING until the user has heard it.
- Heavy renders take a while. Tell the user what's rendering and roughly how long, and check the output exists and plays before saying it's done.
