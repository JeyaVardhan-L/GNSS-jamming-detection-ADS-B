# Deploying the demo app (free)

The app (`app/streamlit_app.py`) only needs the ~0.35 MB of files in `data/demo/` plus four small
packages (`app/requirements.txt`). It does not need the raw data or the `gnssjam` package.

I have NOT deployed it: both hosts need you to sign in with your own account, which I do not do for you.

## Option A: Streamlit Community Cloud (simplest)
1. Go to https://share.streamlit.io and sign in with GitHub.
2. New app > repository `JeyaVardhan-L/GNSS-jamming-detection-ADS-B`, branch `main`,
   main file path `app/streamlit_app.py`.
3. Streamlit finds `app/requirements.txt` next to the app. Deploy. The theme comes from `.streamlit/config.toml`.
4. Put the resulting URL at the top of the README.

## Option B: Hugging Face Spaces
1. https://huggingface.co/new-space, SDK **Streamlit** (free CPU tier).
2. Push this repo (or a copy) to the Space. The Space's README needs this front matter:
   ```yaml
   ---
   title: GNSS Jamming from ADS-B
   sdk: streamlit
   app_file: app/streamlit_app.py
   ---
   ```
   and the dependencies in a root `requirements.txt` (copy `app/requirements.txt`; Spaces reads the root one).

## Run locally
```bash
pip install -r app/requirements.txt
streamlit run app/streamlit_app.py
```

## Rebuilding the demo data
`python -m gnssjam.build_demo` regenerates `data/demo/` from the full pipeline output
(needs the full install and downloaded days; see the README).
