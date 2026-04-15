# Post by Defileo (@defileo)

Source: https://x.com/defileo/status/2043762213597397179
Date: April 13, 2026

## Claude + Obsidian | How to use your second brain

## Your AI forgets everything the moment you close the chat.

Your Obsidian vault is full of notes nobody reads, including you, what if those two problems cancelled each other out?

That's exactly what claude-obsidian does, it's a skill built for Claude Code that turns your Obsidian vault into a persistent, compounding wiki.

[![](https://pbs.twimg.com/amplify_video_thumb/2043713194267656192/img/jkuzV3Keg9FqA6vm.jpg)](blob:https://x.com/a73c06cf-c711-4bba-a660-94d00f1d5ad2)

0:01 / 0:04

This is how it looks: 

<https://github.com/AgriciDaniel/claude-obsidian?tab=readme-ov-file>

Every source you add gets integrated, every question you ask pulls from everything that's been read.
Knowledge compounds like interest, and Claude never forgets what you were working on because the system keeps a hot cache loaded every single session.

This is the complete setup guide follow it step by step and by the end you'll have a working system that gets smarter the more you use it.

## Before we run any commands, here’s the point.

Most Obsidian + AI tools just chat over your vault, AI search with a nicer interface. You still write the notes, make the links, and do the upkeep.

claude-obsidian is different. It follows Karpathy’s LLM Wiki pattern: you drop in a PDF, URL, transcript, anything and Claude builds and maintains the wiki for you.
It extracts concepts, creates structured pages with frontmatter, links everything with wikilinks, flags contradictions, and files it where it belongs.

Each new source strengthens the whole network instead of dumping isolated notes.

Here’s how to set it up.

## Step 1 / What you need before anything else

Three things, get them in this order, first we're gonna download Obsidian:

![Image](media/image_1.jpg)

Here you can get it: 

<https://obsidian.md/>

Download it, it's fully free, create a new vault, this is just a folder on your computer full of markdown files and name it whatever you want.

Then you need, Node.js

Claude Code runs on Node.js 18 or higher, check if you have it:

```
node --version
```

If you see v18+ you're good. If not, download it below, use the LTS version.

![Image](media/image_2.jpg)

<https://nodejs.org/>

## Claude Code

This is the command-line version of Claude that reads and writes files on your computer, we're gonna install desktop version:

![Image](media/image_3.jpg)

Download claude code for desktop 

<https://claude.com/product/claude-code>

## Step 2 / Install claude-obsidian

Open claude, navigate into the Obsidian vault folder you created, then paste this:

```
cd path/to/your-vault
```

Then run these two commands one after the other 1/2:

```
claude plugin marketplace add AgriciDaniel/claude-obsidian
```

2/2:

```
claude plugin install claude-obsidian@claude-obsidian-marketplace
```

Done, the plugin copies all 10 skills into your vault automatically, no downloading files manually, no scripts to run.

[![](https://pbs.twimg.com/amplify_video_thumb/2043757591319162880/img/MSs0I6hiJVs0KnhX.jpg)](blob:https://x.com/004b7104-afa0-41a4-a587-355753126578)

![image](media/image_4.jpg)

How my second brain looks:

## Step 3: First Launch

Still inside Claude Code, type:

```
/wiki
```

Claude will scaffold the full vault structure, it creates all the wiki folders, initializes the hot cache, sets up the index, and shows you exactly what it built before it does anything.
You will see something like this:

```
wiki/
├── concepts/     (frameworks, patterns, ideas)
├── sources/      (ingested documents)
├── entities/     (people, tools, organizations)
├── sessions/     (saved conversations)
├── log.md        (operation history)
├── index.md      (one-line summary of every page)
└── hot.md        (session context cache)
```

That is your second brain, initialized and ready.

## Step 4: The Three Commands You Need

The whole system lives inside three commands, use them daily and the vault builds itself.

## /save

After any conversation where you worked through something valuable, a decision, a concept, a project plan, type:

```
/save
```

Claude reads the full conversation, identifies the key ideas, creates properly formatted wiki pages with frontmatter and wikilinks, files them in the correct folder, and updates the index.
Good conversations do not disappear anymore, they get filed.

## /autoresearch

Want to go deep on a topic? Type:

```
/autoresearch your topic here
```

Claude runs three to five rounds of web research, broad search first, then gap-filling, then following the most important sources.
It synthesizes everything into structured wiki pages with citations and cross-references to related concepts already in your vault.

You can customize what sources it prioritizes by editing:
skills/autoresearch/references/program.md inside your vault.

A medical researcher might add "prefer PubMed" a startup founder might add "focus on founder blogs and case studies" The default works fine for anything general.

## /canvas

When you want to see your knowledge instead of just read it:

```
/canvas describe what you want
```

Claude creates an Obsidian canvas, an infinite visual board, and populates it with the relevant nodes from your wiki.
You can tell it to build flowcharts, knowledge graphs, timelines, or presentation layouts.
Drop images, PDFs, videos, and GIFs onto it directly inside Obsidian, the canvas saves as a .canvas file and opens natively.

## Step 5: The Daily Ingest Loop

This is the core habit. Any time you find something worth keeping, an article, a PDF, a video transcript, meeting notes, this is how you add it.

Drop it in .raw/

The .raw/ folder is your source archive, drag a file in, paste a URL, save a transcript, nothing in here ever gets modified, it is your original record.

Tell Claude to ingest it

```
ingest filename or paste the content
```

Claude runs the wiki-ingest agent, for a typical 20-page document it will create 8 to 15 interconnected wiki pages with an average of 12 wikilinks per page.
Entities get their own pages, concepts get their own pages, contradictions with existing knowledge get flagged with [!contradiction] callouts.
The operation logs to wiki/log.md.

You did not touch a folder, a tag, or a link, it is all done.

Ask anything

```
what do you know about your topic?
```

Claude reads the hot cache, scans the index, identifies the relevant wiki pages, and gives you an answer with citations to specific pages in your vault.
It is citing your own organized knowledge, not its training data.

## How It Stays Cheap as the Vault Grows:

Will it get expensive with thousands of pages? No.

It uses three files, loaded in order:

> hot.md: ~500 words of recent context (about 500 tokens)
> index.md: one line per page, Claude scans it to find what matters.
> Relevant pages only: it loads just the files tied to your question.

So the vault can grow to thousands of pages, and token cost barely changes, you never load everything.

[![](https://pbs.twimg.com/amplify_video_thumb/2043761704828579842/img/iNJDzx_ir4mJwWGJ.jpg)](blob:https://x.com/35e7ca0e-1d10-4bda-9047-c953b7e7608d)

0:12

## What It Looks Like After a Month:

Open Obsidian’s graph view after a few weeks: a color-coded map of what you’ve read and thought, concepts, sources, entities, linked automatically.
Deep topics form clusters, nearby ideas connect, and contradictions get flagged.
The “brain-like” graph Obsidian promised.
That's it.

![image](media/image_5.jpg)
![image](media/image_6.jpg)
![image](media/image_7.jpg)
![image](media/image_8.jpg)
![image](media/image_11.jpg)
![image](media/image_10.jpg)
![image](media/image_12.jpg)
