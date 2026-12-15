# llm-wiki

`llm-wiki` is an agent skill for building and maintaining a Markdown knowledge base. It adapts Andrej Karpathy’s [LLM Wiki concept](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f) for scientific papers. Its PDF extractor reconstructs reading order in two-column layouts and supports figure extraction for vision-capable models. The agent turns papers into linked summaries, answers questions with citations, and flags gaps or inconsistencies as the collection grows.

This repository contains the [skill instructions](SKILL.md) and [Python scripts](scripts/). The agent keeps your original documents in `raw/` and generated pages in `wiki/` inside a **separate workspace you choose**.

## What the skill can do

| Action | What the agent does |
| --- | --- |
| **Init** | Creates the workspace directories, index, overview, and change log while preserving existing files. |
| **Ingest** | Summarizes documents, links related concepts and entities, and updates the index, overview, and log. |
| **Query** | Searches pages by keyword and optional page type, answers with citations to source pages, and offers to save the answer as a synthesis. |
| **Health** | Checks for missing files, empty pages, broken index links, unindexed pages, and missing ingestion records. |
| **Lint** | Reviews content for contradictions, outdated claims, orphaned pages, and missing cross-references. |

## PDF support

The skill extracts text by default and reconstructs reading order for common two-column layouts. With a vision-capable model, the agent can also inspect images and page previews, save selected figures in `wiki/assets/`, and embed them in source pages. The extractor does not perform OCR.
