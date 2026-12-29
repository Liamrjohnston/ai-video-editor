# AI Video Editor

Edit talking-head Reels with Claude Code. No editing app. You drop in raw footage, tell Claude to edit it, and the skills take it to a finished 9:16 video: a tight cut, a consistent layout with captions, sound effects on everything that moves, and motion graphics built from real logos and screenshots.

## Pick your style

The first time you say "edit this", Claude opens a page of example videos and asks which style you want:

- **Clean and simple:** you full screen the whole video, tight cuts, captions, slow zooms and your opening words on screen. No motion graphics.
- **Split screen:** you on the bottom half with what you're talking about on the top half, and you full screen in between.
- **Full cinematic with motion graphics:** motion graphics all the way through, with you switching between half screen, a small panel, full screen and off screen.

Every later video starts from the style you picked. Say "change my style" to pick again. If you want something done differently every time ("captions bigger"), say so and it's remembered. Before anything is built, you see the full plan line by line and approve it.

**Bring your own music and sounds.** Put music you have the rights to use in `music/`, and your own sound effects in `sounds/`. Claude uses your sounds where they fit.

## The skills

Eleven skills in all: the five main ones from the video (with captions split out of style so they're easy to find), the three helpers that ship inside motion-graphics, and three more for the opening, the music and the cover.

| Skill | What it does | Why it exists |
| --- | --- | --- |
| **cut** | Finds your best take of every line and cuts out all the dead air, down to the frame. Checks every join for picture jumps, mic dropouts and uneven voice. | AI cuts tend to chop the end off words or slice a breath in half and leave a weird noise. This one protects every sound and ends a clip 20 ms after the last word. |
| **style** | Remembers the style you picked, codes every line into the layouts that style uses (IN BIG split screen, IN SMALL, OUT full graphic, FULL speaker) and places the speaker and graphics by exact pixels. Slow zooms. Nothing in the phone's crop zone. | Left alone, AI keeps changing the look and puts text where the phone crops it off. This keeps your layout the same every time. |
| **captions** | Makes the captions from your word timings: two or three words a screen, never more than three, placed where they read best in each layout (above your head, in the split-screen seam, low on full-frame shots) and rendered on their own layer. Plain digital font by default, swap it in one line. | Left alone, AI crams long captions all over the screen and on top of your face. This puts them in the right spot every time. |
| **sound-effects** | Puts a sound on every movement at its exact frame, picked from a 45-sound bank, plus your own sounds, for what actually fits. One riser after the hook. Audits the final file and replaces anything wrong. | AI picks the same sound for everything. This picks by fit, gives each sound one job and never repeats one on neighbouring moments. |
| **motion-graphics** | Builds Remotion graphics from real logos and real screenshots, with a camera that moves through one continuous scene. Ships with three helper skills: `cinematic-camera`, `terminal-inserts` and `article-highlights`. | So it doesn't look like generic AI animation. No neon, no glowing gradients, no fake dashboards. Used by the Split screen and Full cinematic styles. |
| **hook-opening** | Designs the first 3 seconds: big on-screen text (3 to 5 words, two lines at most, inside the safe zone, one or two words in an accent colour) that replaces the captions, moves into place once and pops on the key word. Ships a Remotion component and a checker. | Most people decide in the first second or two, and many watch with the sound off. This makes the topic clear on screen before anyone hears a word. |
| **music** | Puts one music bed under the voice: starts after the hook, fades in and out, loops or trims to fit, ducks under every word so the voice stays on top, then levels the file to about -14 LUFS with a true peak under -1 dBTP. Optional second track with a crossfade. You bring your own licensed tracks. | AI music is either buried, too loud or starts over the hook. This keeps the voice first and checks the final loudness by measurement. |
| **cover** | Finds the frame in the first 3 seconds where your hook text is fully on screen, uses that exact frame as the cover, checks the text sits inside the area Instagram's profile grid keeps, and writes the 1080x1920 cover plus a 360x480 grid preview. | The frame with your hook text already says what the video is about. Text near the top or bottom of a 9:16 cover gets cropped off on the profile grid, so this checks it stays inside the crop. |

## Set it up

1. Install the [Claude desktop app](https://claude.ai/download) and open Claude Code.
2. Make a folder called **AI Video Editor** and open Claude Code in it.
3. Paste in the prompt from [SETUP-PROMPT.md](SETUP-PROMPT.md). It installs everything Claude needs: ffmpeg, Python packages, a Remotion project, the official Remotion skill, the caption font and the caption layer.

## Use it

Drop your raw footage into `footage/` and say:

> Edit this.

The first time, Claude asks which style you want. Then it cuts, and shows you a table of which layout each line gets. Approve it (or change any row), and it builds the opening text and any graphics your style uses, places everything, captions it, adds the sound and the music, and makes the cover. Put your own licensed tracks in `music/` first if you want music; none are included. If something's off, tell it what to change in one message.

Works best with talking-head footage shot vertically or in 4K, looking at camera, with a lav or wireless mic.

## What's in here

```
.claude/skills/
  cut/              the cut skill + scripts (transcribe, gaps, dropouts, picture jumps)
  style/            the layout skill + styles.json (the three styles) + layout.json (every pixel) + your saved pick + checks (coverage, side crop)
  captions/         the captions skill + caption maker + Captions.tsx (the Remotion caption layer) + caption check
  sound-effects/    the sound skill + the 45-sound bank + mix builder and audit
  music/            the music skill + mix_music.py (bed under the voice, ducking, loudness audit)
  hook-opening/     the hook skill + HookText.tsx (the first 3 seconds) + hook_check.py
  cover/            the cover skill + make_cover.py (hook text frame, grid-crop check, grid preview)
  motion-graphics/  the graphics gate + logos and approved reference renders
  cinematic-camera/ terminal-inserts/ article-highlights/   helpers the graphics skill uses
music/              your own licensed tracks go here (none are included)
sounds/             your own sound effects go here (optional)
examples/           the page that shows the three styles
my-style.json       your saved style (made on your first edit)
CLAUDE.md           the editing order Claude follows
SETUP-PROMPT.md     the prompt you paste once
```

## Credits

Motion graphics skills adapted from [remotion-motion-graphics-skill](https://github.com/Liamrjohnston/remotion-motion-graphics-skill). Caption font: [Departure Mono](https://departuremono.com) (SIL Open Font License). Some sounds: [Kenney](https://kenney.nl) and Sonic Pi samples, CC0.

## Licence

MIT. See [LICENSE](LICENSE).
