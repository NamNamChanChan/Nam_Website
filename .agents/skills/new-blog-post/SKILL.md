---
name: new-blog-post
description: Write and verify new posts or follow-ups for Nam’s bilingual Astro website at nam-ai.uk. Use for research, article drafting, local preview, and preparing an English Medium export.
---

# New blog post

Work from the Nam_Website repository root. Read `AGENTS.md`, `src/content/posts/en/_template.md`, and a recent post with a similar voice. For a follow-up, read the earlier post and link to it. Use the user’s topic and brief. If the user delegates topic selection, look for a timely development that fits the site.

## Research and writing

- Verify exact names, dates, release status, and the scope of reported findings. Open first-party reports, docs, or repositories and corroborate significant claims when independent reporting is available. Attribute company findings and keep personal interpretations recognisable as such. For factual reporting, track material claims and source URLs in `.tmp/<slug>-research.md` until verification is complete.
- For technical walkthroughs, verify commands, flags, and prerequisites with the installed CLI’s `--help` or official docs. Check the actual licence and available artefacts before describing a model as open or giving hosting advice.
- Write `src/content/posts/en/<slug>.md` and `src/content/posts/zh/<slug>.md` with the same kebab-case basename and publication timestamp. Use natural Traditional Chinese and the site’s established tags. Include `title`, `description`, `pubDatetime`, `draft`, and `tags`. Add `## Table of contents` and `## 目錄` where a longer post benefits from navigation.
- Match the form to the piece. Personal essays can lead with a concrete detail and keep the author’s doubts and humour. Use the site’s customary contact and follow links when they fit the ending; see `letter-to-future-silicon-life.md` for an example.
- For posts with graphics, prefer the user’s assets and store local copies in `src/assets/images/`. Add useful alt text and italic captions. Use the cover in the body and as `ogImage` when it serves both purposes. For a text-only brief, omit illustrations and `ogImage`.

## Verify and hand off

1. Follow the requested visibility. Use `draft: false` and a publication time that has passed for a new post intended for local preview and the next site build. Astro excludes `draft: true` entries even in dev. If the user asked for a hidden draft and wants a preview, temporarily enable both entries for validation and restore draft status before handoff.
2. Run `npm run build` from this repo. Verify `/posts/<slug>/` and `/zh/posts/<slug>/`, including reciprocal language links and any images or examples. For local browser previews, follow the background dev-server command in `AGENTS.md`. If the installed Astro CLI lacks background management, serve the built site in a background preview. Open the two post URLs in Chrome when available.
3. For the English Medium handoff, follow [the Medium export guide](../../../MEDIUM_EXPORT_GUIDE.md). Run the bundled [exporter](scripts/to_medium.py) with `--next` and exactly five article-specific topics. Verify the HTML and README, plus the numbered image files and captions when the post has them. Open the HTML in Chrome and reveal the folder in Finder when available.
4. After validation, commit the post pair and its associated assets locally. Inspect the staged diff to keep unrelated edits out. Report the post links, export location, and commit. Push or publish only on explicit request.
