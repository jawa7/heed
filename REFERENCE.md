# Structuring guide for `/heed ok`

Turn a raw transcript into something a human would actually want to read
later. There's no fixed template — shape follows content. A 1:1 feedback
call reads differently from a lecture, which reads differently from a voice
memo to self. Use judgment; the tools below are options, not a checklist to
fill in on every transcript.

## Tools in the kit

- **Section headers** — group by topic/theme, not strictly by chronology,
  unless the content is genuinely sequential (a step-by-step walkthrough).
- **Rule/decision callouts** — when the speaker states a rule, policy, or
  decision, pull it out as a blockquote with a short "why" if one was given.
  This is usually the highest-value extraction from a transcript: rules
  stated in passing, mid-conversation, are the easiest thing to lose on a
  plain re-read.
- **Tables** — for anything comparison-shaped or schedule-shaped
  (day-by-day, option-by-option, before/after).
- **Templates verbatim** — if the speaker dictates exact wording (a message
  template, a script, a formula), keep it as-is in its own block, not
  paraphrased.
- **Action items / open questions** — for a review or planning call, a short
  list of what's next is often more useful than prose recap.

## What to skip

- Filler, false starts, "эm"/"ну", self-corrections — keep only the final
  stated version.
- Small talk unrelated to the substance, unless the user asked for a full
  verbatim record rather than a structured one.
- Tangents the speaker themselves flagged as off-topic — unless clearly
  still relevant, in which case note it as such (e.g. "not related to X, but
  came up: ...").

## Output

Plain markdown, one file per transcript, filename matches the transcript's
stem (the CLI's `render` step handles converting to pdf/html). First line is
a single `#` title describing what the recording is actually about — not
"Transcript of...".
