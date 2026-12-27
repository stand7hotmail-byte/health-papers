# Health Papers

A static website that lists the 20 newest PubMed health papers with Japanese abstracts, updated weekly by GitHub Actions and hosted on GitHub Pages.

## Setup

1. **Create a DeepL account** and get an API key from https://www.deepl.com/ja/settings-api
2. **Create a Groq account** and get an API key from https://console.groq.com/keys
3. **Add the secrets** to your GitHub repo: Settings → Secrets and variables → Actions → New repository secret
   - `DEEPL_API_KEY`
   - `GROQ_API_KEY`
4. **Enable GitHub Pages**: Settings → Pages → Source → `main` branch, `/ (root)` folder
5. Run locally:
   ```cmd
   set DEEPL_API_KEY=<your-deepl-key>
   set GROQ_API_KEY=<your-groq-key>
   python fetch_papers.py
   ```

DeepL free tier limit is ~500k characters/month. Each weekly update sends up to 20 abstracts (~2,000 chars avg), so ~40k chars/week stays well within the quota. Groq free tier easily covers 20 explanation requests per week.

## Weekly update

A GitHub Actions workflow runs every Monday at 09:00 UTC. It:
1. Fetches the 20 newest PubMed records via NCBI E-utilities
2. Translates abstracts to Japanese via DeepL API
3. Generates plain-language explanations via Groq API
4. Generates `index.html`
5. Commits and pushes to `main`

## License

MIT — full text in the `LICENSE` file.
