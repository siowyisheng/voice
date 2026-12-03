# 1. Local open models trained on a consenting Donor

Status: accepted

## Context

The goal is one great Voice that blends the sound and delivery of two YouTube commentators, and that people want to listen to because it doesn't sound like typical TTS. We considered:

- hosted voice-design APIs (ElevenLabs and similar): best out-of-the-box quality, but paid and locked in;
- hosted TTS with style prompts (OpenAI): cheap, but limited to stock voices;
- local open models: free, private, and trainable.

Cloning the commentators themselves was rejected: they haven't consented.

## Decision

Voices are produced by local open-source Engines running on the user's own NVIDIA RTX 3080. Each Voice is learned from a consenting Donor: a speaker from an openly licensed dataset, the user, or a friend who agrees in writing. We start with zero-shot cloning and fine-tune only if the result still sounds like AI.

Takes are not monetized, so non-commercial model and dataset licenses (e.g. F5-TTS, XTTS, Expresso) are acceptable.

## Consequences

- No running cost and no vendor lock-in, but quality depends on our Donor choice and tuning work.
- If Takes are ever monetized, every Engine and Donor dataset must be re-checked for commercial licensing.
- The app has to run on the user's machine (GPU), not in a hosted environment.
