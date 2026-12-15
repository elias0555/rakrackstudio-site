# RakRack Studio website

Source of https://rakrackstudio.com, served by GitHub Pages.

- `index.html` is the whole site (styles, scripts and font are inline).
- `og.jpg` is the image shown when the link is shared.
- `CNAME` tells GitHub Pages which domain to serve.

- `update_from_steam.py` refreshes screenshots, sections, pictures and trailer from the Steam page and YouTube; `.github/workflows/update.yml` runs it every day (or by hand from the Actions tab).
