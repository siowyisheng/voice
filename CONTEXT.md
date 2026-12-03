# Voice

A text-to-speech studio: you paste a Script, pick a Voice, and get back a Take you can play, download, and time.

## Language

### Voices

**Voice**:
A synthetic speaker with a fixed sound (pitch, timbre, warmth) and a default delivery (pace, tone, emphasis), learned from one Donor's recordings.
_Avoid_: speaker, model, preset

**Donor**:
The consenting human whose recorded speech a Voice is trained on. A Voice never has a Donor who hasn't consented.
_Avoid_: source speaker, actor, reference voice

**Voice Traits**:
The short list of qualities that defines a Voice, such as "mid-low male, fast conversational pace, dry/wry, expressive emphasis". This list is the brief a Voice is built from and judged against.
_Avoid_: style, vibe, persona

### Producing audio

**Engine**:
A speech-synthesis model that turns a Script into a Take in a given Voice. Engines are interchangeable.
_Avoid_: model, backend, TTS

**Script**:
The text a user submits to be spoken.
_Avoid_: input, prompt, text

**Take**:
One audio file produced by speaking a whole Script in one Voice.
_Avoid_: output, render, clip, generation

**Chunk**:
A run of whole sentences from a Script, spoken separately and then joined into a Take.
_Avoid_: segment, part

### Timing

**Duration**:
The exact playing time of a Take, measured after it is produced.
_Avoid_: length, runtime

**Estimated Duration**:
A prediction of a Script's Duration in a given Voice, shown before any audio is produced.
_Avoid_: estimate, predicted length
