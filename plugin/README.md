# AUTOPSY X for Claude

Ask Claude why something failed, and it investigates your logs together with your source code. The plugin adds one tool, `investigate_failure`, and a skill that tells Claude how to use it: build the timeline, check the lead against the code, list other explanations, and propose the smallest repair with a regression test.

## Requirements

Python 3.11 or newer, available as `python` on your PATH. There is nothing else to install.

## Use

Open your project in Claude Code and ask, for example, "Why did checkout fail? The log is logs/checkout.log", or run `/autopsy:investigate`.

## Limits and privacy

- The tool reads only files inside the open project, up to 30 files and 500 KB per call. It accepts logs and source code in most languages.
- It never runs your code and makes no network requests. Its results, which include log lines, go to Claude as part of your conversation, so remove secrets from logs first.
- The lead comes from matching known error signatures and can be wrong. Call mapping and the connection leak check cover Python only.
- It runs on your computer, in Claude Code. claude.ai and the phone apps need the web connector instead.
