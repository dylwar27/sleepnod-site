# sleep-nod.com

The Sleep Nod site. Three pages: Home, Works, Store.

- `language.md` holds the words. Edit it, save, and the preview reloads.
- `works.json` holds the works. `pull-works.py` writes it from the vault pages. Edit the vault, not this file.
- `static/` holds the design: tokens, buttons, layout, fonts, the wordmark.
- `images/` holds pictures named in `language.md`.
- The fonts are DM Mono and PT Sans Narrow, under the SIL Open Font License. The licence texts sit beside the font files in `static/fonts/`.

```bash
python3 live.py
```

Opens a live preview. It shows blanks in brackets and empty picture slots. The note in the corner lists what is still open and switches to the site as it will publish.

```bash
python3 build.py --check
```

Lists the blanks still open and anything that looks wrong.

```bash
python3 pull-works.py
```

Pulls the works list from the vault again. The vault is expected at `../sleep-nod`. It also prints notes for the editor, such as a year that differs between a works page and the About timeline, or a line it could not read as a work. If a works page or the About timeline is missing or empty, it stops and leaves `works.json` as it was.

A push to `main` builds and publishes the site with GitHub Pages, once the repo has Pages on with its Source set to "GitHub Actions". Python 3 only, no packages to install.

This repo is public. Anything typed in `language.md` can be read here, including lines the site holds back. `PLAN.md` has the steps for the first push and for moving the domain.
