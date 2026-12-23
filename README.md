# Health Papers

A static website that lists the 20 newest PubMed health papers with Japanese abstracts, updated weekly by GitHub Actions and hosted on GitHub Pages.

## Setup

1. **Create a DeepL account** and get an API key from https://www.deepl.com/ja/settings-api
2. **Add the secret** to your GitHub repo: Settings → Secrets and variables → Actions → New repository secret → `DEEPL_API_KEY`
3. **Enable GitHub Pages**: Settings → Pages → Source → `main` branch, `/ (root)` folder
4. Run locally: `python fetch_papers.py`

DeepL free tier limit is ~500k characters/month. Each weekly update sends up to 20 abstracts (~1,000 chars avg), so ~20k chars/week stays well within the quota.

## Weekly update

A GitHub Actions workflow runs every Monday at 09:00 UTC. It:
1. Fetches the 20 newest PubMed records via NCBI E-utilities
2. Translates abstracts to Japanese via DeepL API
3. Generates `index.html`
4. Commits and pushes to `main`

## License

MIT — full text in the `LICENSE` file.
