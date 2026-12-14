---
name: llm-wiki
description: Query and maintain a personal wiki of LLM knowledge. Wiki is an growing knowledge base, where entries are first processed and converted into wiki pages. These pages can be queried and updated acting as knowledge/memory support for the generated answers.
---

# LLM Wiki
## Actions
1. **Init**: create a new wiki base. Use Init Workflow.
2. **Ingest**: process the raw file and summarize it into a wiki page. Use Ingest Workflow.
3. **Query**: read index to find and read relevant pages to generate an answer based on queried knowledge. Use Query Workflow
4. **Health**: check wiki base for basic errors. Run every session. Use Health Workflow.
5. **Lint**: expensive optimization of the knowledge base. Use Lint Workflow.

## Wiki Directories
```
raw/              # Fixed source files - never modify these files
wiki/
	index.md      # Table of contents for the wiki - update when applying changes
	log.md        # Append-only choronological record
	overview.md   # Summary of the wiki and its purpose
  sources/      # One summary page per source document
  entities/     # People, companies, projects, products
  concepts/     # Ideas, frameworks, methods, theories
  syntheses/    # Saved query answers
```

## Page Format
```
title: "Page Title"
type: source / entity / concept / synthesis
tags: [Keyword Tags]
sources: [Source Pages]
last-updated: YYYY-MM-DD
```

## Init Workflow

Triggered by: "init"

Initialize the wiki base structure defined in Wiki Directories using `scripts/init_wiki.py`.

Steps:
1. Locate the repository root (the directory containing `SKILL.md` and `scripts/`).
2. Run `python3 scripts/init_wiki.py` from the repository root. If working from another directory, run `python3 <root>/scripts/init_wiki.py --root <root>` instead. Requires Python 3 and uses only the standard library.
3. Review the script output: `created:` lists newly created directories and files, while `exists:` lists items that were already present. The script is idempotent and never overwrites existing files or modifies files in `raw/`.
4. Verify that `raw/` and `wiki/` exist, including `wiki/index.md`, `wiki/log.md`, `wiki/overview.md`, and the `sources/`, `entities/`, `concepts/`, and `syntheses/` subdirectories.
5. If this is a fresh wiki, ask the user for the wiki's topic and purpose, update `wiki/overview.md` accordingly (setting `last-updated` to `YYYY-MM-DD`), and append an initialization entry with the date to `wiki/log.md`. If the wiki already existed, report its current state without changing existing pages.

## Ingest Workflow

Triggered by: "ingest"

Process the given raw file and store its summary in a wiki page.

Steps:
1. Read the raw file and extract its content.
2. Read the `wiki/index.md` and `wiki/log.md` to get the current context of the wiki.
3. Generate a `wiki/sources/<source_name>.md` page with the summary of the raw file according to the templates below.
4. Update the `wiki/index.md` to include the new source page.
5. Update the `wiki/overview.md` to include the new source page.
6. Update/create entity and concept pages as needed based on the content of the raw file.
7. Update/create concept pages as needed based on the content of the raw file.
8. Update the `wiki/log.md` with a record of the ingestion, including the source file name and date.

### Default Source Page Template:
```
title: "Page Title"
type: source / entity / concept / synthesis
tags: [Keyword Tags]
sources: [Source Pages]
last-updated: YYYY-MM-DD

## Summary
<Summary of the raw file content. No more than 5 sentences.>

## Key Points (No more than 10)
- <Key point 1>
- <Key point 2>
...
- <Key point N>

## Connections
<Relations to other entities and concepts IN THIS WIKI.>
- [[Entity/Concept Name]]: <Description of the connection>
- [[Entity/Concept Name]]: <Description of the connection>

## Contradictions
<Relations to other entities and concepts IN THIS WIKI that contradict this page.>
- [[Entity/Concept Name]]: <Description of the contradiction>
```

### Scientific Paper Source Page Template:
```
title: "Page Title"
type: source
tags: [Keyword Tags]
sources: [Source Pages]
last-updated: YYYY-MM-DD  

## Abstract
<Summary of the abstract. No more than 5 sentences.>

## Key Contributions (No more than 5)
- <Contribution 1>
- <Contribution 2>
...
- <Contribution N>

## Methodology
<Summary of the methodology. No more than 5 sentences.>

## Results
<Summary of the results. No more than 3 sentences.>

## Connections 
<Relations to other entities and concepts IN THIS WIKI. No more than 5 connections.>
- [[Entity/Concept Name]]: <Description of the connection>
- [[Entity/Concept Name]]: <Description of the connection>
```

## Query Workflow

Triggered by: "query"

Steps:
1. Read the `wiki/index.md` and look for relevant pages based on the query.
2. Read these pages
3. Generate an answer based on the content of the relevant pages, including citations to the source pages.
4. Ask wheather to save the answer as a synthesis page in `wiki/syntheses/`. If yes, create a new synthesis page with the answer and update `wiki/index.md` and `wiki/log.md` accordingly.

## Health Workflow

Triggered by: "health"

Check the wiki for basic errors using `scripts/health.py`.

Steps:
1. Run `python3 scripts/health.py --no-save` from the repository root (or `python3 <root>/scripts/health.py --root <root> --no-save` from another directory). Exit codes: `0` = healthy, `1` = issues found, `2` = wiki not initialized.
2. If exit code is `2`, offer to run the Init Workflow first.
3. Present the summary and list every inconsistency to the user: structural issues, empty/stub pages, broken index links, unindexed pages, and sources missing an ingest record in `wiki/log.md`.
4. Ask the user whether to save the report as `wiki/health-report.md`. If yes, run `python3 scripts/health.py --yes`.

## Lint Workflow

Triggered by: "lint"

Thorough check of the knowledge base for inconsistences. 

Check for:
- contradictions between pages
- stale claims that newer sources have superseded
- orphan pages with no inbound links
- important concepts mentioned but lacking their own page
- missing cross-references

Output a lint report and ask if the user wants it saved to `wiki/lint-report.md`.
