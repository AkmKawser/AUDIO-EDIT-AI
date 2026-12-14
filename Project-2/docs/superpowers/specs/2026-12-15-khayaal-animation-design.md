# Khayaal (Acoustic): animated dance video

**Status:** approved, with credits added. **Date:** 2026-12-15.

## What it is for

A short hand-drawn style dance film that acts out the lyrics of the 50-second acoustic clip, in the mood of the two reference animations. Original figures and choreography.

## Goals

- Tells one clear story that follows the lyrics line by line.
- Every caption appears exactly when the line is sung.
- Movement breathes with the song (about 87.2 BPM, one beat every 0.688 s).
- Looks like one film, in the style of the approved 10-second test.

## Not included

- No copying of characters, choreography or artwork from the references.
- No drawn faces, no lip-sync, no camera cuts to close-ups.
- No changes to the song.

## Approaches considered

| Way | Trade-off | Decision |
|---|---|---|
| Drawn by code | Exact timing, easy changes, local; simpler movement | **Chosen** |
| AI video generator | Richer look; figures drift between shots, loose timing, credits and uploads | Not chosen |
| Hand-drawn key poses, animated by code | Closest to references; needs a lot of drawing | Not chosen |

## Look

- **Man:** charcoal, filled, sketched outline.
- **Woman:** white light lines, translucent, long hair and skirt that trail behind her.
- **Background:** grey textured paper with soft tree silhouettes. It turns deep blue when the rain begins.
- **Captions:** the line in italic, the English under it, bottom centre. Spelling follows `audio/input/Lyrics/Lyrics.txt`.
- **Format:** widescreen 3840x2160 (4K), 24 frames a second, MP4 with the song.

## Scenes

The sky colour, the distance between the two, and the white ribbon carry the story: apart, meeting, lost, searching, joined.

| # | Time (s) | Line | English | What happens |
|---|---|---|---|---|
| 0 | 0.00–5.45 | (piano intro) | | Fade in on the trees. A single white feather drifts down past him as he sits curled up. |
| 1 | 5.45–8.20 | Soone-soone khwaaboon mein | In lonely, lonely dreams | He sits alone, head down. Motes drift. |
| 2 | 8.20–10.85 | khoye-khoye hum | lost and adrift | He lifts his head. She gathers out of white specks. |
| 3 | 10.85–13.70 | Tere hi khayaalon se | just thoughts of you | She turns closer; he rises to one knee. |
| 4 | 13.70–16.45 | akhiyaan hain nam | leave my eyes wet | Their fingers almost touch. A tear falls; she scatters. |
| 5 | 16.45–19.10 | Kaisa yeh khumaar hai | What is this haze | The specks circle him; he stands, unsteady, turning. |
| 6 | 19.10–21.20 | jab se ho tum | ever since you came? | She reappears behind him and mirrors his turn. |
| 7 | 21.20–23.90 | Dil ko ik pal mile | One moment my heart is found | They join: a spin and a lift. The brightest moment so far. |
| 8 | 23.90–26.60 | aur ik pal mein gum | the next it's lost | At the top of the lift she bursts into specks. His arms close on nothing. |
| 9 | 26.60–30.35 | Rabba, mainu samjaavaan tu | O God, make me understand. | He drops to his knees and looks up; a single shaft of light falls on him. |
| 10 | 30.35–33.15 | Chhadd teri baanhaan nu | If I leave your arms, | A white ribbon appears in his hands, stretching to her faint shape far off. It slips free. |
| 11 | 33.15–37.65 | Kitthe, oh, kitthe main phiraan? | where, oh, where would I wander? | He walks, searches left and right, the ground scrolling; at last he stops, head bowed. |
| 12 | 37.65–41.35 | Ajj baarishaan de naal tu | Today, along with the rains, you | First drop on his head. Rain begins, background turns blue, splashes form her. |
| 13 | 41.35–44.05 | Jag se faraar yoon | run away from the world, just like that, | Trees dissolve; the two dance freely in open blue, leaving the floor. |
| 14 | 44.05–49.66 | Hoke mujh mein barsa | and pour yourself down into me. | They embrace; she turns to rain and pours into him. His outline glows white. He stands calm, face up; the white feather settles in his open hand. Fade out from 48.2. |

## Opening credit

- Two lines in dark green with a soft glow, no background: "Singer : Akm Kawser" and "Animation Created by : Akm Kawser".
- They write themselves on (0.5 to 3.5 s), in the upper middle, in the feather's path.
- The feather lands on the name at 4.2 s as light sweeps across it.
- The names fade out (5.0 to 5.45 s) and the feather slips to the floor.
- No song title, no original-song line, no end card.

## Constraints

- Python with Pillow and numpy, plus ffmpeg, all already on this computer. No uploads, no paid services.
- Line times come from the captions in your song video.
- All fading, rain and specks are generated, so the same run always gives the same video.

## How it is put together

- `scripts/khayaal_animation.py` grows out of the test script, which is then removed.
- Separate parts for: figure drawing, scene list with key poses, effects (specks, rain, ribbon, light, feather), background, captions, rendering.
- A stills mode renders any moment for checking before a full render.
- Output: `audio/output/Khayaal animation 4K.mp4`.

## Improvements over the test

- More key poses per scene, so movement is less stiff; hands and feet lead and the body follows.
- Weight shifts and turns land on the beat.
- Sharper 4K lines.

## How it will be checked

- One still per scene reviewed for broken limbs, figures off screen and unreadable captions.
- Motion checked from strips of consecutive frames for jumps.
- Length matches the song (49.66 s) and sound is present.
- You judge the movement and feeling by watching it.

## Left to the builder

Exact poses, speck and rain density, line thickness, how the trees dissolve.
