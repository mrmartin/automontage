# nápěvky

Write down any sound as a melody — a sentence, a blackbird, a creaking door — the way Leoš Janáček did.

Janáček carried a notebook for forty years and wrote down what people *sounded* like: the tune, rhythm and
temper of an utterance, on a stave, without caring much for the words. He called them *nápěvky mluvy*,
speech melodies, and he did the same for birds, dogs, hens, the sea and a squeaking gate. `napevky` is a
command-line tool that does this for an audio file: it separates the tone, the cadence and the character of
a sound from whatever it says, and engraves them.

```
$ napevky examples/kennedy.wav --title "“Ask not what your country can do for you”"
kennedy.wav: 12 notes, Allegretto (quarter = 111), senza misura, bass clef, voice register -> examples/kennedy.svg
```

![Ask not what your country can do for you](examples/kennedy.svg)

A hymn tune on a trumpet has a pulse, so it gets bars, and its own tuning is noted underneath:

![Jesu, geh voran](examples/hymn.svg)

A robin, three octaves up:

![Robin](examples/robin.svg)

More in [`examples/`](examples/), each made from the open-licensed recording beside it
(a question, a reader, a trumpet lick, a rooster).

## Install

```
pip install .            # SVG, MEI and MIDI output
pip install ".[pdf]"     # also PDF and PNG
pip install ".[dev]"     # everything, plus the test suite
```

Python 3.10 or newer. Audio is read with libsndfile (wav, flac, ogg, mp3); anything else (m4a, video
files …) is decoded through `ffmpeg` if it is installed.

## Use

```
napevky recording.wav                       # → recording.svg
napevky recording.m4a --start 12.5 --end 16 # only that snippet
napevky *.wav -o scores/ -f svg,pdf,mid,wav # several inputs, several outputs
```

| Output | What it is |
| --- | --- |
| `svg`, `pdf`, `png` | the engraved score |
| `mei` | the score as [MEI](https://music-encoding.org), to open in an editor or convert |
| `mid` | MIDI of the notation |
| `wav` | the notation played back by a plain synthetic voice — listen to it against the original |
| `plot` | a diagnostic picture: the measured pitch track, the events found in it, and the notes written |

Things you may want to override (`napevky --help` lists all of them):

| Option | Default | |
| --- | --- | --- |
| `--register` | `auto` | `voice` listens between 55 Hz and 1.1 kHz (speech, song, instruments, mammals); `high` between 0.6 and 10 kHz (birds, whistling) |
| `--meter` | `auto` | bar the music only if it has a convincing beat; `free` never bars; `3/4`, `6/8` … force a metre |
| `--bpm` | inferred | fix the tempo |
| `--key` | `auto` | `none` never prints a key signature; a number sets it in fifths (`-3` = three flats) |
| `--clef` | `auto` | `treble`, `bass`, `treble8va`, `treble15ma`, … |
| `--tuning` | `auto` | follow the source's own tuning when it clearly has one; `fixed` holds a′ = 440 Hz |
| `--title`, `--subtitle` | file name | heading and a small line for place, date, speaker |
| `--no-character`, `--no-dynamics` | | leave out the expression word, or dynamics and hairpins |

## What ends up on the page

- **Pitch.** One note per syllable (or per bird element, per knock) at the pitch it is heard at, snapped to
  the nearest semitone as Janáček did. A syllable that audibly bends gets a second note under a slur; a real
  slide gets a glissando line; a quick scoop becomes a grace note.
- **Rhythm.** Ordinary note values against an inferred tempo. Speech is written *senza misura* — measured
  values, no barlines — which is how Janáček wrote most of his short utterances; a sound with a convincing
  pulse gets a time signature and bars.
- **Character.** Dynamics relative to the snippet's own level, hairpins where it swells or fades, accents,
  staccato, breath marks, a tempo word and one expression word (*agitato*, *parlando*, *lamentoso* …) derived
  from rate, range, contour and articulation — never from the meaning of the words, which the program does
  not know.
- **What the staff cannot say** is said underneath: the duration in seconds (Janáček timed his late
  notations with a Hipp chronoscope), the ambitus, the rate, and the source's tuning when it is not a′ = 440.
- **Sounds without pitch** — knocks, claps, footsteps — are written as ×-noteheads placed by brightness.
- **Very high sounds** use the 8va and 15ma treble clefs; three octaves up, where no clef exists, the staff
  is plain treble with the remark *sounding three octaves higher*.

## How it works

```
samples ─► analysis ─► segment ─► gestures ─► rhythm ─► spelling ─► expression ─► notation ─► Verovio
           pitch,      syllables, tremolo,    tempo,    tuning,     dynamics,     measures,   SVG, PDF,
           loudness    glides     trills      grid,     key, clef   character     ties, MEI   MIDI
                                              metre
```

1. **Pitch** (`pitch.py`, `analysis.py`). A probabilistic-YIN tracker (Mauch & Dixon 2014) written for this
   project, with one change that matters for speech: periodicity is measured by normalised
   cross-correlation rather than YIN's difference function, so a voice whose loudness changes from one
   glottal cycle to the next — fast or agitated speech — still reads as voiced. A Viterbi pass chooses the
   pitch path and the voiced/unvoiced decision together. The sound is analysed twice, with windows suited
   to a voice and to a bird, and the reading that explains more of the sound as pitch is kept.
2. **Events** (`segment.py`). Stretches of voicing are cut into syllables at loudness valleys, as a
   phonetician's syllable-nucleus script does. Inside each syllable the pitch contour is described by an
   optimal chain of plateaus and straight glides (dynamic programming); plateaus become notes. A glide is
   notated only when it would be heard as one ('t Hart's glissando threshold). A run of small steps with
   nothing re-articulating between them is one slide, not a chromatic scale.
3. **Gestures** (`gestures.py`). Repetitions too fast to count become a tremolo; fast two-note
   alternations become a trill.
4. **Rhythm** (`rhythm.py`). Time is counted in 24ths of a beat, so halves, quarters, thirds and sixths of
   a beat are all whole numbers and each beat is either binary or ternary — which keeps every result
   writable. Tempo, phase and each beat's subdivision are chosen together by minimising onset error plus a
   cost for complicated subdivisions, with a prior that puts the commonest note value at a quarter, eighth
   or sixteenth of a beat near walking pace. Nobody keeps time through a breath, so each phrase finds its
   own footing on the beat and the silences between phrases stretch to whole beats. Onsets that land on
   the same grid slot become grace notes. A metre is printed only when the fit is tight enough to believe.
5. **Spelling** (`spelling.py`). If the source is in tune with itself but not with a′ = 440 (a trumpet, a
   choir), its own reference is followed and reported. Pitches are spelled on the line of fifths around
   the best-fitting key, without double accidentals; the clef is the one that needs fewest ledger lines.
6. **Engraving** (`notation.py`, `render.py`). Durations are split at beats and bars, tied, dotted,
   grouped into tuplets and beamed; accidentals follow bar-by-bar convention with courtesy accidentals; the
   result is written as MEI and engraved by [Verovio](https://www.verovio.org).

## Honest limits

- **It hears one voice.** Two people talking at once, or a bird over traffic, will be read as whichever is
  more periodic at each moment.
- **Semitones are a decision, not a measurement.** Speech does not live in twelve-tone equal temperament;
  rounding to it is what Janáček did and what makes the result playable, but the `plot` output shows how
  far each note was moved.
- **Tempo is ambiguous by an octave** for any music, and more so for speech: the same utterance can be
  written in eighths at ♩ = 140 or sixteenths at ♩ = 70. The program prefers a beat near walking pace;
  `--bpm` overrides it.
- **Rough sounds** — a crow, a bark, a creaky voice — have weak pitch. They are written with approximate
  pitches or ×-noteheads, and the result is closer to a sketch than a transcription.
- **The character word is a rule table**, not a judgment. It describes rate, range and contour.

## Development

```
pip install -e ".[dev]"
pytest
```

The tests synthesise melodies with known notes, rhythms and metres and check that they come back, and
check that every score the program writes is valid, complete in every bar, and engraves.

The program was developed against 48 open-licensed recordings of speech in several languages and moods,
birds, animals, instruments and noises; a few whose licences plainly allow redistribution are in `examples/` with their
attributions.

## Recordings

The recordings in `examples/` keep their own licences; see
[`examples/ATTRIBUTION.md`](examples/ATTRIBUTION.md).
