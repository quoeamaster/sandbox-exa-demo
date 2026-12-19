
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


