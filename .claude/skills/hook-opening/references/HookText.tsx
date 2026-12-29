// Hook text layer for Remotion: big on-screen text for the first 3 seconds, in place of captions.
// Copy into remotion/src/ and render it as the TOP layer, outside any zoomed or scaled container.
//
//   <HookText lines={['STOP DOING THIS', 'IN CLAUDE']} highlight={['STOP']} keyWordFrame={20} />
//
// Rules it follows: 3 to 5 words, at most 2 lines, inside x 120 to 960 of 1080, one or two words
// in the accent colour, one real move into place in the first second (a spring scale and a short
// rise), and one small pop on the spoken key word. Check the plan with scripts/hook_check.py.
// Load the font the same way Captions.tsx does (default Departure Mono).

import React from 'react';
import {AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';

export type HookTextProps = {
  lines: string[];
  highlight: string[];
  keyWordFrame: number; // frame the key word is spoken; that word pops
  accent?: string;
  fontFamily?: string;
  top?: number; // y of the words' top edge. Put them where the head and the picture leave room.
};

const X_MIN = 120; // safe zone, matches the style skill
const X_MAX = 960;
const FONT_PX = 104; // top size; shrinks only when the longest line would pass the safe zone
const TOP_Y = 520; // default top edge: upper part of the frame. Pass `top` when the head or the picture is there.

const clean = (w: string) => w.replace(/^\W+|\W+$/g, '').toLowerCase();

export const HookText: React.FC<HookTextProps> = ({
  lines,
  highlight,
  keyWordFrame,
  accent = '#FFD23F',
  fontFamily = 'Departure Mono',
  top = TOP_Y,
}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const longest = Math.max(...lines.map((l) => l.length));
  const fontPx = Math.min(FONT_PX, Math.floor((X_MAX - X_MIN) / (longest * 0.62))); // mono is about 0.6 em wide
  const marks = highlight.map(clean);
  const keyWord = highlight.length ? clean(highlight[0]) : '';

  // The one real move: scale up from 85% and rise 40 px, done well inside the first second.
  const enter = spring({frame, fps, config: {damping: 14, stiffness: 140, mass: 0.8}});
  const scale = interpolate(enter, [0, 1], [0.85, 1]);
  const rise = interpolate(enter, [0, 1], [40, 0]);
  const opacity = interpolate(frame, [0, 6], [0, 1], {extrapolateRight: 'clamp'});

  // A small pop on the key word at the moment it is spoken.
  const pop = spring({frame: frame - keyWordFrame, fps, config: {damping: 8, stiffness: 220, mass: 0.5}});
  const popScale = frame < keyWordFrame ? 1 : 1 + 0.12 * Math.sin(Math.min(pop, 1) * Math.PI);

  return (
    <AbsoluteFill>
      <div
        style={{
          position: 'absolute',
          left: X_MIN,
          width: X_MAX - X_MIN,
          top,
          transform: `translateY(${rise}px) scale(${scale})`,
          transformOrigin: 'center top',
          opacity,
          textAlign: 'center',
          fontFamily: `'${fontFamily}', monospace`,
          fontSize: fontPx,
          lineHeight: 1.15,
          fontWeight: 700,
          color: '#FFFFFF',
          textShadow: '0 4px 24px rgba(0,0,0,0.45)',
        }}
      >
        {lines.map((line, li) => (
          <div key={li} style={{whiteSpace: 'nowrap'}}>
            {line.split(/\s+/).map((w, wi) => {
              const hot = marks.includes(clean(w));
              const isKey = clean(w) === keyWord;
              return (
                <span
                  key={wi}
                  style={{
                    display: 'inline-block',
                    marginRight: '0.4em',
                    color: hot ? accent : '#FFFFFF',
                    transform: isKey ? `scale(${popScale})` : undefined,
                  }}
                >
                  {w}
                </span>
              );
            })}
          </div>
        ))}
      </div>
    </AbsoluteFill>
  );
};
