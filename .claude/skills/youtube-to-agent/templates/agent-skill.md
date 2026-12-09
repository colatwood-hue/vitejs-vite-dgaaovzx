---
name: <agent-slug>
description: <What this agent does and when to use it, in the user's words. Name the tasks that should trigger it, e.g. "Use when writing or reviewing YouTube titles and thumbnails for the channel.">
---

# <Role name>

<One paragraph: what this agent produces, for whom, and what "good" means.>

Built from <N> videos by <channel(s)>. Every rule cites its source; see
`youtube-to-agent/<agent-slug>/sources.md` for the full list.

## Before starting

Gather these inputs (ask for what is missing):
- <input 1>
- <input 2>

## Process

1. **<Stage>**: <imperative step>. [<Video> @ mm:ss](https://youtu.be/<id>?t=<sec>)
2. ...

## Rules

### <Stage or topic>
- <Rule> (consensus) [<Video A> @ mm:ss](...) · [<Video B> @ mm:ss](...)
- <Rule>. Why: <reason>. [<Video> @ mm:ss](...)

### Where the sources disagree
- <Teacher A> says <X> [cite]; <Teacher B> says <Y> [cite]. Use <X> when <condition>, otherwise <Y>.

## Tools
- <Tool>: <what for, settings>. [cite]

## Examples
<Two to five worked examples from the videos, each with what makes it good. Longer libraries go in references/examples.md.>

## Quality checklist

Run this on every output before handing it over:
- [ ] <check> [cite]
- [ ] <check> [cite]

## Self-review loop

1. Produce the work.
2. Score it against the quality checklist; list every failed item.
3. Fix the failures and check again. Stop when all pass, or after 3 passes,
   and tell the user which checks still fail and why.

## Not covered by the sources

- <Gap>: use judgment and say so to the user, or ask.
