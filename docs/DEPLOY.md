# Deploying the app and the guide (free)

I have not deployed anything. Both steps need you to sign in with your own accounts, which I do not do. I could not check the current
screens of Streamlit Community Cloud or GitHub, so the button names below come from how they looked when written. If a label differs,
the order of the steps still holds.

What the app needs: the files in `data/demo/` (about 0.8 MB: `hexes`, `coverage`, `events`, `spoofing`, `localisation` parquet files and
`case_studies`, `validation`, `sources` and `meta` JSON), `src/gnssjam/coverage.py` (the app adds `src` to its path), and the six packages
in `app/requirements.txt`. It does not need raw data, DuckDB or the rest of the `gnssjam` package. That is small enough for the free tier.

## A. The app on Streamlit Community Cloud
1. Make sure the latest commits are on GitHub: `git push` from this repository, then check https://github.com/JeyaVardhan-L/GNSS-jamming-detection-ADS-B shows them. The repository must be public (it is).
2. Open https://share.streamlit.io in a browser.
3. Click **Continue with GitHub** (or **Sign in**) and sign in with the GitHub account that owns the repository.
4. If GitHub asks to authorise Streamlit, click **Authorize**. If it asks which repositories to share, pick **Only select repositories** and choose `GNSS-jamming-detection-ADS-B`.
5. Click **Create app**, then **Deploy a public app from GitHub**.
6. Fill the form:
   - Repository: `JeyaVardhan-L/GNSS-jamming-detection-ADS-B`
   - Branch: `main`
   - Main file path: `app/streamlit_app.py`
   - App URL (optional): choose a name such as `gnss-jamming-adsb`
7. Click **Advanced settings**. Set **Python version** to 3.13 (the pinned `pandas` and `numpy` in `app/requirements.txt` need 3.12 or newer). Leave **Secrets** empty: the app has none.
8. Click **Deploy**. Streamlit installs `app/requirements.txt` (it looks next to the main file) and starts the app. The first start takes a few minutes. The log is under **Manage app** in the bottom right.
9. When the page loads, check three things: the map shows hatched grey areas over oceans, the sidebar "View" box lists the four case studies, and the "India" view shows Amritsar / Jammu as "not judged".
10. Copy the URL, replace "not deployed yet" in the README's "Try it" section with it, commit and push.

If the build fails: open **Manage app**, read the last red line of the log. The two likely causes are a Python version below 3.12 (go back to step 7) and a package version that Streamlit's index does not have yet (change the pin in `app/requirements.txt`, push, and the app redeploys by itself).

The app sleeps after a period without visitors and wakes on the next visit with a short delay. That is normal on the free tier.

## B. The field guide on GitHub Pages
1. Open https://github.com/JeyaVardhan-L/GNSS-jamming-detection-ADS-B in a browser and sign in.
2. Click **Settings** (the tab on the right of the repository menu).
3. In the left menu click **Pages**.
4. Under **Build and deployment**, set **Source** to **Deploy from a branch**.
5. Under **Branch**, choose `main` and the folder `/docs`, then click **Save**.
6. Wait one to two minutes and reload the Pages screen. It shows "Your site is live at https://jeyavardhan-l.github.io/GNSS-jamming-detection-ADS-B/".
7. Open that address. The contents page loads, and figures load from `assets/`. `docs/.nojekyll` already stops GitHub from rebuilding the pages.
8. Put the address in the README next to "Read the guide first", commit and push.

## Hugging Face Spaces (alternative to A)
1. https://huggingface.co/new-space, SDK **Streamlit**, free CPU tier.
2. Push this repository to the Space. The Space needs this header at the top of its `README.md`:
   ```yaml
   ---
   title: GNSS Jamming from ADS-B
   sdk: streamlit
   app_file: app/streamlit_app.py
   ---
   ```
   and a root `requirements.txt` with the contents of `app/requirements.txt`.

## Run locally
```bash
pip install -r app/requirements.txt
streamlit run app/streamlit_app.py
```

## Rebuilding the demo data
After new analyses, run `python -m gnssjam.build_demo` (hexagons, coverage, events) and `python -m gnssjam.demo_extras`
(case studies, localisation, validation, sources) with the full install and the processed days present. Keep `data/demo/` under
a few megabytes. `tests/test_app.py` renders every view of the app on the committed files.
