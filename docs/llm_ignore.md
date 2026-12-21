
This file is to be ignored by the LLM (claude)

## EXA api key setup (linux | mac)

API key could be gain from [here](https://exa.ai/docs/get-started/quickstart#macos%2Flinux)

After getting the API key, remember to set in as env var
```bash
export EXA_API_KEY="your-api-key"
```
---

## after dockerfile(s) created... what to do

```
cd sandbox-exa-demo && cp .env.example .env   # add EXA_API_KEY
docker compose up -d && docker compose exec sandbox bash
claude
```
OR use tmux instead
```
docker compose up -d && docker compose exec sandbox tmux new -A -s claude-session
```
OR simply build the image(s) locally
```
docker compose build
```

---

## from exa setup page

### 1. setup prompt

[original]
```text
Context:
- Integration: Exa API
- Use case: for general purpose

Run `npx skills use "https://github.com/exa-labs/agent-skills" --skill "build-with-exa"` and follow the generated skill instructions now. Read its complete output, redirecting it to a temporary file first if necessary. Resolve relative paths from the supporting-files directory it provides.

The build-with-exa skill is the canonical source of truth for the Exa API. Consult it for API usage and follow its guidance rather than guessing or relying on memory. Use the context above about what I'm building to choose which Exa endpoints and options fit best. If my app gives an LLM web search as a tool, also follow the skill's guidance on what to add to that LLM's system prompt.

Set up my `EXA_API_KEY` using the secret or environment-variable mechanism for my coding tool.

Start by reading and following the skill instructions, then help me implement this in my project.
```

[claude-harness]
```markdown
Context:
- Integration: Exa API
- Use case: general purpose
- Scope: this project only. Do not install, configure, or write anything outside this project folder.

1. Install the skill at project level. 
Install the `build-with-exa` skill from https://github.com/exa-labs/agent-skills into this project at `.claude/skills/build-with-exa/`. Copy the entire skill folder (SKILL.md and all supporting/reference files), not just SKILL.md. Do not use `npx skills`, do not install it globally, and do not touch `~/.claude/` or any other user-level config. If you clone the repo to get the files, clone it to a temporary location and delete the clone afterwards.

2. Read the skill
   Read SKILL.md in full, plus any supporting files it references. Resolve relative paths from the skill's folder. Treat this skill as the canonical source of truth for the Exa API: follow its guidance rather than guessing or relying on memory. Use the context above to choose which Exa endpoints and options fit best. If my app gives an LLM web search as a tool, also follow the skill's guidance on what to add to that LLM's system prompt.

3. Set up EXA_API_KEY at project level
   Read the key from a `.env` file in the project root. Create `.env` with an `EXA_API_KEY=` placeholder if it doesn't exist (I'll fill in the value myself), and make sure `.env` is listed in `.gitignore`. Do not write the key to shell profiles, global environment variables, or any file outside this project.

4. Dependencies
   This project uses uv. Add any packages with `uv add`; never use pip or anything globally.

Start by installing and reading the skill, then help me implement this in my project.
```

### 2. add exa skill

```bash
npx skills add exa-labs/agent-skills --skill "build-with-exa"
```

### 3. info on exa (dashboard)

info as [here](https://dashboard.exa.ai/api-keys?utm_source=docs&utm_medium=docs&utm_campaign=get_key_card)

---

## skills to be installed for vibe coding

| skill name | description |
| ---------- | ----------- |
| i have adhd | https://github.com/ayghri/i-have-adhd/blob/main/skills/i-have-adhd/SKILL.md |
| build with exa | https://github.com/exa-labs/agent-skills |
| optional (ponytail) | https://github.com/DietrichGebert/ponytail/blob/main/skills/ponytail/SKILL.md |

---

## create a PR (branch and commit)

```bash
  git switch -c 001-search-create-exa-search-request
  git add docs/PRD/001-search-create-exa-search-request.md \
          search/app/main.py search/app/models.py search/app/exa_search.py search/app/output_schemas.py \
          search/tests/ search/pyproject.toml search/uv.lock
  git commit -m "search: validated Exa search request (auto/deep), output_schema + schema repository"
  git push -u origin 001-search-create-exa-search-request
```


