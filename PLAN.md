# Plan: new sleep-nod.com on own hosting

## What this replaces

The Obsidian Publish site at sleep-nod.com: Home, About, Live Works, Dance for Film, Collaborations, Music and Sound, Writing.

## What the new site is

Three pages from the design: Home, Works, Store. Static files, built by `build.py`, hosted on GitHub Pages.

- Words: `language.md`.
- Works: the vault. `pull-works.py` reads the five works pages and the About timeline and writes `works.json`. Title, year, kind, description and link come from there.
- Look: `static/`, copied from the design system.

## What changes from the current site

- Five works pages become one Works page with a filter. Old addresses such as /Live+Works send the visitor to the filtered list.
- No embedded players. A work links out to its video, album or book, where the vault has a link for it.
- One link per work. The extra Apple Music and Tidal album links are not shown.
- "Lately" becomes "Now". The books move to the Store page.
- The Mission paragraph and the "Video for other artists" paragraph are not in the design.
- The collaborators sentence is shorter.
- The Spotify (Dylan Ward) profile link is not in the footer or the Store.
- The three sub-sections of Collaborations and the Related list on Music are gone.

## Where the build differs from the mock, on purpose

- Rows show the vault's own description and title, not the mock's shortened lines.
- A work with no link in the vault gets no link. The mock sent every row to the Vimeo profile.
- Blanks in brackets and empty picture slots are left off the published site.
- The Support section, its buttons and the sponsor line show once `support link` is a real link.
- On a narrow screen, a work with no link has no empty line under it.

## Before the push

Everything in this repo is public once it is pushed. That includes `language.md`, this file and `WORKLOG.md`. A line the site holds back, such as a blank or the Support text, can still be read here.

Read the published view first: `python3 live.py`, then "See it as it will publish" in the corner note.

## The one push

The push goes to a GitHub repo with Pages on and its Source set to "GitHub Actions". The workflow then builds the site and publishes a preview at the github.io address. The preview tells search engines to stay away.

The repo is `dylwar27/sleepnod-site`. Pages is already on there with that Source. This folder is connected to it, and the new site sits on top of the old Astro code as one commit. The old code stays in the history. The branch `local-build` here keeps the two earlier local commits.

The push is one command, run in this folder:

- `git push -u origin main`

If it prints "fatal" or "error", stop there. It never needs `--force`.

## After the preview looks right

Do these in order. Each one is a click of Dyl's.

1. GitHub, account Settings, Pages: add sleep-nod.com as a verified domain. It gives a TXT record to add in Cloudflare. This keeps anyone else from claiming the domain on GitHub.
2. The repo's Settings, Pages: set the custom domain to sleep-nod.com. Use the bare name, not www.
3. Cloudflare DNS: delete every A, AAAA and CNAME record on sleep-nod.com and on www. Then add the records below. Set each new one to "DNS only" (grey cloud). Leave the mail records (MX, TXT) alone.
   - A record for sleep-nod.com: 185.199.108.153
   - A record for sleep-nod.com: 185.199.109.153
   - A record for sleep-nod.com: 185.199.110.153
   - A record for sleep-nod.com: 185.199.111.153
   - CNAME for www: dylwar27.github.io
   - If there is a CAA record, it has to allow letsencrypt.org.
4. Back in the repo's Pages settings, wait for the DNS check to pass. Then tick "Enforce HTTPS". The certificate can take up to a day.
5. Run the workflow again: Actions, "Deploy to GitHub Pages", Run workflow. Setting the domain does not rebuild the site. Until this run, the live domain serves the preview build. Search engines are told to skip it, and its "Not found" page has no styles. If this run fails and its message names "address:", the address line at the top of language.md does not match the domain. Fix the line and push.
6. Check the live site:
   - https://sleep-nod.com/ opens, and http:// and www send the visitor to it.
   - View source on the home page: there is a "canonical" line and no "noindex" line.
   - https://sleep-nod.com/sitemap.xml opens.
   - https://sleep-nod.com/Live+Works and https://sleep-nod.com/About land on the new pages.
7. Then take the domain off Obsidian Publish and cancel it.

## Still open

- Which repo the push goes to.
- Blanks and pictures: `python3 build.py --check`.
- The facts on the Home page that are not in the vault. Dyl reads them before the push.
- The Cloudflare records have not been read. Step 3 is written from GitHub's instructions, not from what is in the account now.
