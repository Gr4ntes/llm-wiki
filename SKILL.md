---
name: llm-wiki
description: Query and maintain a personal wiki of LLM knowledge. Wiki is an growing knowledge base, where entries are first processed and converted into wiki pages. These pages can be queried and updated acting as knowledge/memory support for the generated answers.
---

# LLM Wiki
## Actions
1. **Ingest**: process the raw file and summarize it into a wiki page. Use Ingest Workflow.
2. **Query**: read index to find and read relevant pages to generate an answer based on queried knowledge. Use Query Workflow
3. **Health**: check wiki base for basic errors. Run every session. Use Health Workflow.
4. **Lint**: expensive optimization of the knowledge base. Use Lint Workflow.

## Wiki Directories
```
raw/              # Fixed source files - never modify these files
wiki/
	index.md      # Table of contents for the wiki - update when applying changes
	log.md        # Append-only choronological record
	overview.md   # 
```

## Page Format
```
title: "Page Title"
type: source / entity / concept / synthesis
tags: [Keyword Tags]
sources: [Source Pages]
last-updated: YYYY-MM-DD
```

## Ingest Workflow


