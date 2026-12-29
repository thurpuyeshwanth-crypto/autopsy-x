# AUTOPSY X | Software failure investigation

Local semester prototype. Use Python 3.11 or newer. Extract the ZIP first.
On Windows double-click Start.bat. The first start installs the dependencies, which takes about a minute. The browser opens by itself once the app is ready. Keep the window open while you use it, and press Ctrl+C to stop. If port 8048 is taken, the app uses the next free one and prints the address.

Manual setup from this folder

    python -m venv .venv
    .venv\Scripts\activate
    python -m pip install -r requirements.txt
    python -m unittest -v
    python app.py

On macOS/Linux use python3 to create the environment and source .venv/bin/activate to activate it. Visit http://127.0.0.1:8048.

## Online models

Copy .env.example to .env, paste a free key from Google Gemini, Groq or OpenRouter, save it, and refresh the page. One key is enough. Then pick the model beside Investigate. The rules answer at once, and the model's explanation replaces them when it is ready. All five roles are answered in one request, because free tiers limit requests per day. If the service fails, the rules answer and the page says why. A model can be overloaded or reach its free limit per minute: wait a little or pick another one.

Your logs and code are sent to the service. Passwords, keys, tokens and email addresses are removed first where recognised, which is best effort. Google uses free-tier data to improve its products, so do not use it for confidential files. Never share .env. If this folder is synced to a cloud drive, .env is synced too. To change the models offered, edit models.py.

These free services do not offer fine-tuning (checked December 2026). Accuracy comes from the error guide in plugin/autopsy_core.py, the instructions in app.py and the exact code lines sent with each request. Measure changes with the benchmark.

## Generative mode with Ollama

Start Ollama locally and use an installed local instruction model. For example, download one with `ollama pull qwen2.5-coder:7b` if your computer can run it. Choose Ollama model, enter qwen2.5-coder:7b and click Investigate. Check the name beside each role. Five sequential prompts share evidence and previous findings. Each has a 120 second timeout. Invalid output or service failure switches remaining roles to rules. Rules only uses deterministic rules. Never present rules output as model output.

## Claude plugin

The plugin folder makes the same rule-based analysis available inside Claude Code, where Claude does the reasoning instead of Ollama. It needs Python on the PATH and no other packages. Install it from this folder:

    claude plugin marketplace add .
    claude plugin install autopsy@autopsy-tools

Once this folder is in a GitHub repository, others can replace the dot with owner/repo. The web app and the plugin share plugin/autopsy_core.py. See plugin/README.md for use and limits.

## Website, and connector for claude.ai and phones

claude.ai and the phone apps cannot run a program on your computer, so they need AUTOPSY at a web address. api/mcp.py is that version. Claude passes it the log and code from the chat, it returns the analysis and stores nothing. It uses no API key, because Claude does the reasoning. To try it here, run `python api/mcp.py`.

The website and the connector share one address, online since 28 December 2026:

- https://autopsy-x.vercel.app is the website, for anyone with the link.
- https://autopsy-x.vercel.app/mcp is the connector. To add it, open claude.ai, then Customize, Connectors, Add custom connector, and choose No sign-in. The Free plan allows one custom connector. Connectors added there also work in the phone apps.

Everyone can use the rules on the website. AI there needs an access code, so that strangers cannot use up the free allowance. It stays off until these are set as secrets in the Vercel project, followed by a new deployment:

- AUTOPSY_ACCESS_CODE: at least 12 characters. Shorter ones are ignored and AI stays off.
- GROQ_API_KEY or GEMINI_API_KEY, or both.

Set each one with `npx.cmd vercel env add NAME --environment production --sensitive --project autopsy-x`, which asks for the value. To stop someone who has the code, change it and deploy again. With an online model, files also go to that service. Files sent to it are analysed in memory and not stored.

.vercelignore lists what is uploaded, which never includes .env, the tests or the benchmark. To put a change online, commit it on main first. Vercel accepts only commits by the owner of the Vercel project, so the website is published from the website branch with that account's name:

    git checkout website
    git -c user.name=dell93478-del -c user.email=dell93478-del@users.noreply.github.com merge --no-ff main -m "Publish the website"
    npx.cmd vercel deploy --prod --project autopsy-x --yes
    git checkout main

There is no login or usage limit beyond the access code. Add both before offering it to companies.

## Three-minute demonstration

1. Scroll through the opening, then click Open this case. Each bone of the spine on the left is a part of the log, and the broken one is where the errors start. The code opens at the acquire call, marked in yellow. Open checkout.log and compare its error lines.
2. Drag the Timeline slider from two to four events. The log and the spine follow. The last successful order occupies the final slot. Use Calls to trace checkout to save_order, which is marked red as a possible leak. Select a box to see its callers and calls.
3. Discuss competing explanations such as slow writes. The log alone cannot prove a leak.
4. Open Repair and click Check this repair. The fake pool has two slots. Compare success counts and connections still held after a failed write. This tests repaired.py, a reviewed reference matching the displayed diff, independent of model suggestions.
5. Download the Markdown or JSON report. In Files, add another small source file and its .log, or paste an error. Load the sample brings the first case back.

## Design and limits

FastAPI serves a plain HTML/JS interface from the ui folder.

- **History:** each investigation is saved in the browser (IndexedDB) with a copy of its files, the newest 50 at most. It never leaves the computer. It belongs to one address, so it looks empty if the app starts on another port. Delete entries on the Files page.
- **Folders:** drop one anywhere. Up to 30 files and 480 KB are taken: logs first, then the code they name, then the newest code. Dependency and build folders are skipped.
- **Evidence levels:** Strong, Medium or Weak come from fixed rules in `weigh()` in plugin/autopsy_core.py. They say how directly the files support a cause and are not a probability.
- **Likely lines:** when a log gives no line number, up to three Python lines able to raise that error are shown as likely, not proven. With more candidates none is named.
- **Repair:** the original and the suggested code stand side by side. A model's answer is compared only when it names one function in your files. The simple comma repairs are checked again, but nothing is run.
- **PDF:** Report, then Save as PDF, opens the browser's print window.
- **Beginner mode:** explains the rules' findings in simple words, and asks an AI model to do the same on the next run.

 DESIGN.md explains its look and rules. The font is Archivo, under the SIL Open Font License. Python AST collects static call names. Line-based log parsing sorts ISO timestamps assuming one time zone. Undated lines, such as stack traces, stay with the line above. Logs and source in most languages are accepted. The files themselves are checked too, with or without a log: full syntax for Python and JSON, calls that leave out an argument in Python, and a dot typed for a comma in the main curly-brace languages. Nothing is executed. A slip that is still valid code, such as [1.2] for [1,2], shows only in the log of a run. The call graph and leak check cover Python only. Error signatures select up to four local guide entries, earliest error first, and keyword overlap retrieves up to four file excerpts for generation. This is lexical RAG. No embedding model, vector database or fine-tuning is included. Five roles use one model, with separate prompts in Ollama and one combined prompt online. The Calls view is a diagram of functions and their calls, with the full list below it. Model evidence IDs are filtered but claims still need review.

Use only small trusted, sanitized text files. Folder selection reads matching files immediately into the browser. Up to 30 files and 500 KB per selection. Avoid secrets, virtual environments, large repositories and private logs. Uploaded sources are never imported or executed. They leave this computer only if you choose an online model. Treat generated patches, tests and exported Markdown as untrusted. Review before applying. Only the included fixture can be replayed. Keep the local server private, because it can use your keys. No authentication or persistent database.

The unit tests check behavior, including simulated model calls, the plugin server and the web connector. They do not measure accuracy. The benchmark does.

## Benchmark

    python benchmark/run.py
    python benchmark/run.py --model qwen2.5-coder:7b
    python benchmark/run.py --model groq/openai/gpt-oss-120b --set languages

The first command scores the rules and needs no packages. The others also score a local or online model and need the environment from the setup above. Use --set to score one set, since free tiers have daily limits. All write a table to benchmark/results.

There are 70 incidents in benchmark/cases, with the known causes in benchmark/answers.json. In 60 the cause is one the guide covers, in 5 it is not, and in 5 nothing failed.

The first 20 were used to find and fix weaknesses in the rules. The new 20 were written and scored before those fixes, and the rules were not adjusted until other languages were added, so quote the new set.

| Correct diagnosis | Before the fixes | After |
|---|---|---|
| First 20 | 15/20 | 20/20 |
| New 20 | 7/20 | 18/20 |

The 30 incidents in other languages were written before support for them was added. They cover Go, Rust, C, C++, Java, Kotlin, C#, PHP, Ruby, Swift, Dart, Perl, JavaScript, TypeScript, SQL, Bash, Elixir and Scala.

| Correct diagnosis | Before other languages | After |
|---|---|---|
| Other languages 30 | 5/30 | 30/30 |
| New 20 | 18/20 | 19/20 |

30/30 is optimistic: the error signatures were written by the author of the incidents, who had seen them. It shows that these errors are recognised, not that every error is. Nine earlier incidents were relabelled because the larger guide now names their cause instead of answering Insufficient evidence.

The remaining miss is a helper function that returns a connection its caller releases. Earlier scores are in rules-before-fixes.md and rules-before-languages.md.

 When the cause is outside the guide, the rules should answer Insufficient evidence. The score also records whether the answer points to a line that shows the failure, leaks found and missed, and time taken.

Online models on the 30 incidents in other languages, 28 December 2026:

| Model | Marked automatically | After reading the answers | Average time |
|---|---|---|---|
| Groq openai/gpt-oss-120b | 28/30 | 29/30 | 3.4 s |
| Gemini gemini-3.5-flash-lite | 27/30 | 28/30 | 3.7 s |

Each model gave no answer once. The automatic marking missed correct answers for incidents 68 and 70, and accepted a wrong one from Gemini for incident 64 (a missing comma instead of a missing brace). The models also saw the lead from the rules, so this does not show what they would find alone.

Limits to state when quoting a score. The incidents are small and were written for this project, partly to expose known weaknesses, so the score does not predict accuracy on real systems. The Python, Dart, Perl and Bash errors and most Node errors come from running the buggy code. The errors for languages not installed here, two Node errors and the other log lines are written by hand in each language's usual format. Model answers are marked by searching for expected words, so read them before quoting the number. Both sets were written by the same author who changed the rules, so incidents collected by someone else would be a stronger test. No set counts as unseen any more, so add fresh incidents before claiming accuracy again.
