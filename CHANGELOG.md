# Changelog

## 1.1.1 — Stability and reliability

- Require explicit note-writing commands in Ask mode; casual questions and other Oracle modes no longer create files.
- Match relationship questions against indexed titles, aliases and note paths regardless of capitalization; ask about ambiguous matches instead of choosing silently.
- Validate settings, preserve a backup before repairing invalid fields, display a recovery notice and save atomically.
- Resolve possessive pronouns when model-assisted follow-up planning is unavailable.
- Keep source excerpt line ranges accurate when passages are split or shortened; flag retrieval-budget truncation.
- Synchronize version labels, make the legacy terminal import-safe and implement its status command.
- Add isolated regression coverage for stability issues.

## 1.1.0 — Deeper vault conversations

- Rank passages across notes using natural-language words, aliases, tags and model-generated search terms.
- Resolve follow-up questions from the current conversation and ask when references are ambiguous.
- Gather supporting passages across more notes and follow relevant outgoing links and backlinks.
- Add optional local embedding search for notes and older discussion, with visible fallback when its model is unavailable.
- Add named conversations, searchable paged history, Markdown/JSON export and conversation deletion.
- Preserve 1.0.8 chat logs through an automatic database migration; keep chats, summaries and pins separate.
- Summarize older discussion while retaining the full log, and let users pin facts, decisions or ideas.
- Cite numbered passages with note paths and line ranges; open saved excerpts and mark unavailable or missing citations.
- Stream replies, add a responsive Stop control, and mark stopped or failed replies as incomplete in saved history.
- Detect added, edited, renamed and deleted notes automatically, reusing unchanged entries.
- Use separate indexes for each vault, keep same-named notes distinct and save indexes atomically.
- Preserve previous readable entries when files or folders cannot be accessed, and keep the previous index on cancellation or save failure.
- Add AI/indexing settings, clearer model error recovery, and fix the manual up-to-date notification.
- Replace tests that depended on private vault data or a live model with isolated, repeatable checks.

## 1.0.8 — Saved conversations and reindex progress

- Save a separate chat history for each vault and restore recent messages after restarting.
- Recall relevant older discussions when answering, developing ideas, and drafting notes.
- Browse the complete saved conversation with the Chat log button.
- Show a dedicated reindex header, progress bar, and scanned/total note count.
- Keep a clear completion message visible after indexing, including skipped files; show failures separately.


## 1.0.7 — Free constellation movement

- Pan the constellation map in any direction by dragging with the left mouse button.
- Keep clicking a star to recenter the map on its note.

## 1.0.6 — Constellation starfield

- Added a twinkling starfield and star-shaped note markers with soft halos.
- Added moving lights along links between notes.
- Centered the selected note when the map opens or recenters.

## 1.0.5 — Constellation map navigation

- Added zoom controls and Ctrl+scroll zooming to the constellation map.
- Added middle-button dragging to pan across larger vault maps.

## 1.0.4 — Constellation and Oracle modes

- Added a constellation map for exploring linked vault notes.
- Added Oracle modes to find connections, summarize topics, and develop ideas.

## 1.0.3 — Note writing and clickable sources

- Added a New note editor for writing and saving note contents directly to the vault.
- Made answer sources clickable so their notes open in Obsidian.
- Stored vault-relative note paths in the index to resolve source links.

## 1.0.2 — Mythic visual refresh

- Reworked the desktop palette with deep sea tones, aged gold, and sea-glass accents.
- Added a classical title treatment and oracle-inspired interface labels.

## 1.0.1 — Chat improvements

- Added a dedicated bottom chat bar that stays visible in compact and maximized windows.
- Let the assistant answer general questions when no matching vault notes are found.

## 1.0.0 — Desktop release

N.E.M.O. is now delivered as a Windows desktop application with a portable download and optional installer.

- Added a chat window for asking questions about an Obsidian vault.
- Added vault selection and reindexing from the app.
- Added relationship answers that follow Obsidian wikilinks.
- Added note drafting that writes Markdown into the selected vault and preserves existing files.
- Added a connection check for Ollama and the configured model.
- Added GitHub release update checks.
- Made reindexing local and showed note-by-note progress instead of waiting for a model request for each note.
- Moved application settings and the private search index to the user's Windows profile when running the packaged app.
- Kept the vault index out of Git and the distributable application.

## Earlier releases

Versions 0.1 through 0.9.1 developed the project structure, vault indexing, local model integration, search, conversation context, and the relationship graph. See the repository history for those changes.

