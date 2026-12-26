# Health Papers

A static website that lists the 20 newest PubMed health papers with Japanese abstracts, updated weekly by GitHub Actions and hosted on GitHub Pages.

## Setup

1. **Create a Google AI Studio account** and get a Gemini API key from https://aistudio.google.com/apikey
2. **Add the secret** to your GitHub repo: Settings → Secrets and variables → Actions → New repository secret → `GEMINI_API_KEY`
3. **Enable GitHub Pages**: Settings → Pages → Source → `main` branch, `/ (root)` folder
4. Run locally: `python fetch_papers.py`

Gemini Flash-Lite free tier is enough for weekly updates (20 abstracts ~1,000 chars avg each, plus short explanations).

## Weekly update

A GitHub Actions workflow runs every Monday at 09:00 UTC. It:
1. Fetches the 20 newest PubMed records via NCBI E-utilities
2. Translates abstracts to Japanese via Gemini API
3. Generates explanations (2-3 sentence summaries) via Gemini API
4. Generates `index.html`
5. Commits and pushes to `main`

## License

MIT — full text in the `LICENSE` file.
