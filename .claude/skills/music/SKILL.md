---
name: music
description: "Put one music bed under the voice of a talking-head Reel: starts after the hook, fades in and out, trimmed or looped to the video length, ducked under speech so the voice always stays on top, then levelled to about -14 LUFS with a true peak under -1 dBTP. Optional second track with a 1 second crossfade. Your own licensed tracks only; none ship with this repo. Use after the sound effects are mixed."
---

# Music

Music done badly buries the voice, starts over the hook, cuts off mid-note or makes the whole video louder than every other Reel in the feed. This skill puts one bed under the voice, keeps the voice on top and levels the finished file. It does not touch the picture.

## Your tracks

- **The repo ships no music.** Drop your own tracks into `music/` in your project folder. Only use tracks you have the rights to use, for example ones you pay for or that come with a licence for social video.
- Any audio file ffmpeg reads works: mp3, wav, m4a, flac.
- Pick a track that is already moving at the start, not a slow intro. Instrumental sits under speech far better than anything with vocals.

## Rules

- **Music starts after the hook.** Default 3.0 seconds (`--start`). The first seconds are the voice and the hook text on their own.
- **Fade in over 0.5 s, fade out over the last 1.5 s.** No hard start, no hard stop.
- **Trimmed or looped to the video length.** A short track loops; a long one is cut.
- **The voice always stays on top.** The bed is ducked with `sidechaincompress` keyed on the voice, so it drops under every word and comes back in the gaps. The bed starts at -18 dB (`--music-db`) before ducking; go lower if you can hear it fighting the words.
- **Final loudness about -14 LUFS integrated, true peak -1 dBTP or lower.** Two-pass loudnorm on the whole mix.
- **A second track is optional.** `--music2` with `--switch-at SEC` crossfades into it over 1 second at that time.
- **The video stream is copied, never re-encoded.** Only the audio changes.

## Step 1: mix

Run this on the video with sound effects already mixed in (so the voice, the effects and the music are levelled together):

```bash
.venv/bin/python .claude/skills/music/scripts/mix_music.py mix --video edits/<video>/v3.mp4 --music music/track.mp3 --out edits/<video>/v4.mp4
```

Options: `--start 3.0`, `--music-db -18`, and for two tracks `--music2 music/other.mp3 --switch-at 20`.

Give the user two or three versions with different tracks and everything else identical, and let them pick. Number each version; never overwrite one they accepted.

## Step 2: audit

```bash
.venv/bin/python .claude/skills/music/scripts/mix_music.py audit edits/<video>/v4.mp4 --reference edits/<video>/v3.mp4
```

It reports integrated loudness and true peak, and fails if:

- the mix is louder than the target (above -12.5 LUFS) or quieter than -15.5 LUFS,
- the true peak is above -1 dBTP,
- the music raises the level by more than 3 LU over the bare voice, which means it is burying the voice. With `--reference` it compares against the voice-only video; without it, it compares the level before and after `--start`.

Fix at the cause (lower `--music-db`, try another track), mix again and re-audit.

## Step 3: listen

**An audit is not listening.** Mark listening PENDING until a person has heard it at normal speed on a phone, with the first words, the music start, every loud word and the ending in mind.

## Rules to keep

- Own licensed tracks only. Never download or add music without the user's say.
- Music after the hook, voice always on top, about -14 LUFS, peak under -1 dBTP.
- Audit the encoded file. Listening stays PENDING until someone listens.
