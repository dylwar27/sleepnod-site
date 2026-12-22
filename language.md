> **The words on sleep-nod.com.**
> The words on the pages are in this file, except the works themselves.
> Works come from the vault: title, year, kind, description and link.
>
> **To edit:** change a line and save. With `python3 live.py` running, the page in the browser reloads by itself.
>
> **How this file reads**
> - A line that starts with `>` is a note, like this one. Notes never show on the site.
> - `#` and `##` headings name a place on the site. Leave their names as they are.
> - `###` headings are items in a list: a date in Now, a row in Selected works, a book. Add one, delete one, move one.
> - A `name: text` line is a short label. Keep the name, change the text. Leave the text empty and the site leaves that label off. Where a word is needed, it uses a plain one of its own: in the menu, a page title, the Works list, a book's button and a link's label.
> - Any other line is running text and shows as a paragraph. `*italic*` and `[a link](https://example.com)` work.
> - Capitals in square brackets, like `[VENUE]`, mark a blank still to fill. The published site leaves out any line that still has one. The live preview shows them.

# Site

name: Sleep Nod
address: https://sleep-nod.com

> The Support section, the Support buttons and the sponsor line show on the published site once "support link" is a real link.
support button: Support the work
support link: [LINK: the page where someone gives]
sponsor line: Sleep Nod is an independent project fiscally sponsored by FACT/SF.

> A picture with no file yet: "hide" leaves it off the published site, "show" keeps the plain colour block.
empty pictures: hide

## Menu

home: Home
now: Now
works: Works
store: Store
about: About

## Footer links

### Vimeo
link: https://vimeo.com/dfw

### Spotify
link: https://open.spotify.com/artist/3PC1rlD58rhkVWrjNw7ZbJ

### Apple Music
link: https://music.apple.com/us/artist/dylan-ward/1611048240

### Substack
link: https://sleepnod.substack.com

## Not found

> The page someone lands on when an address has no page.
title: Page not found
button: Go to the home page

# Home

## Hero

headline: Unusual art in unusual spaces.

Sleep Nod is the work of Dyl RFW: dance, film, music and writing, made in the Bay Area. Its mission is reviving a sense of excitement in the arts and local communities.

## Pictures

> The two pictures under the opening lines: a small upright one, then a wide one.
> Put the file in the images folder and write its name after "image:", exactly as the file has it, capitals included.
> "alt:" says what is in the picture, for people who can't see it.

### Detail still
image:
alt:
caption: [CAPTION: work, place, year]

### Wide still
image:
alt:
caption: [CAPTION: work, place, year. Photo: name]
link: https://vimeo.com/dfw
link label: Watch on Vimeo

## Now

label: Now
title: What Sleep Nod is making in 2027

> Each item: "when" is the date on the left, the paragraphs are the text, "where" is the small line under it.
> "highlight: yes" turns the date yellow. Use it once.

### MOLT
when: Mar 19–20, 2027
highlight: yes

An evening-length dance show by Teo Lin-Bianco. Dyl RFW performs a duet with Teo.

where: [VENUE], [CITY]

### No One Will Ever Love You More Than You Are Capable of Handling
when: June 2027

A solo choreographed by Petra Zanki and performed by Dyl RFW. It was first shown in progress at Out of Nowhere in Seattle in 2017 and at WOW Café Theatre in New York in 2018. Sleep Nod is reviving it, with a work-in-progress showing in June.

[YOUR LINE: one sentence that opens toward the theme]

where: [VENUE], San Francisco

### No Haiku
when: 2027

A four-minute dance comedy film made with Anima Productions and edited by Bennett Torres. Two dancers try to bring a lost pet back from the afterlife. Festival submissions begin in January.

where: Film, 4 minutes

### Fantasia 2027
when: Late 2027

An immersive theater dance party with Bay Area artists from the rave, contemporary art and Burning Man art scenes. It is an homage to the artist Colin Ward and includes some of his artwork.

where: [VENUE], [DATE]

### CRFW Place
when: Ongoing

The archive of the artist Colin Ward: music, painting, video, photography and press. Sleep Nod produces it.

link: https://crfw.place
link label: Visit crfw.place

## Selected works

label: Works
title: Selected works
button: See all works

> Each heading is the title of a work as the vault has it. The order here is the order on the page.
> Year, kind and description come from the vault. The row shows the first sentence of the description.
> To use other words for one row, add a line under its heading, like this:
> line: A 12-minute solo at GreenSpace in New York.

### Glass Wing

### Semi-Stone

### Caution Signs

### Responsibilities

### ArtPG

### Whyers

### No Haiku

### The Lesser Evils

### WORK (or Magic Thinking)

### MELODY NELSON

## Wide picture

> The one wide picture between Selected works and About.

### Stage still, seen from the dark
image:
alt:
caption: [CAPTION: work, place, year. Photo: name]

## About

label: About
title: Dyl RFW

Dyl RFW makes dance, film, music and writing. Seattle, 2010–2018. New York, 2018–2023. Now the Bay Area.

Collaborators include Petra Zanki, Dayna Hanson, Jeffry Frace, Lars Jan / Early Morning Opera, Aaron Sarles and Anima Productions.

The mission has two halves. One is reviving what came before. The other is bringing the new threads together: new art audiences, new landscapes for local arts, and new ways of making and presenting work that take care of both artists and audience.

## Support

> The button and the sponsor line under it are in Site, at the top of this file.
label: Support
title: Sleep Nod is raising $20,000 for 2027.

It pays artist fees, rehearsal space and venues for the June showing and Fantasia 2027.

# Works

title: Works

Live work, dance for film, collaborations, music and writing, on one page, newest first. Film and video link out to Vimeo.

## Featured films

> Two pictures above the list: a small upright one, then a wide one.

### Film still
image:
alt:
caption: [FILM TITLE, YEAR]
link: https://vimeo.com/dfw
link label: Watch on Vimeo

### Film still
image:
alt:
caption: [FILM TITLE, YEAR. Running time]
link: https://vimeo.com/dfw
link label: Watch on Vimeo

## List

> The list itself comes from the vault. These are the words around it.
> The filter buttons. Live, Film, Music and Writing are also the word on each row.
filter name: Filter by medium
all: All
live: Live
film: Film
collaborations: Collaborations
music: Music
writing: Writing

> The word on a row for a collaboration, and for a work with no year:
collaboration: Collaboration
no year: n.d.

> {shown} and {total} become numbers.
count: Showing {shown} of {total}
more: Show more works
end: All {total} shown. End of the list.

> The link at the end of a row, by where it goes:
vimeo: Watch on Vimeo
spotify: Listen on Spotify
amazon: Buy the book
substack: Read on Substack

# Store

title: Store

Three books from Sleep Nod, published in 2026. Each is sold through Amazon.

## Books

> Each heading is the title of a book as the vault has it. The description and the Amazon link come from the vault.
> "line:" replaces the vault's description for that book. A paragraph adds a second line under it.
> "cover:" is a file in the images folder.

### Glass Wing
note: Book, 2026
cover:
alt:

[YOUR LINE: one sentence that opens toward the theme]

details: [PRICE]. [FORMAT, PAGES]
button: Buy the book

### Semi-Stone
note: Book, 2026
cover:
alt:

[YOUR LINE: one sentence that opens toward the theme]

details: [PRICE]. [FORMAT, PAGES]
button: Buy the book

### Caution Signs
note: Book, 2026
cover:
alt:

[YOUR LINE: one sentence that opens toward the theme]

details: [PRICE]. [FORMAT, PAGES]
button: Buy the book

## Music

label: Music

Music released as Sleep Nod and as Dylan Ward is on Spotify and Apple Music.

### Listen on Spotify
link: https://open.spotify.com/artist/3PC1rlD58rhkVWrjNw7ZbJ

### Listen on Apple Music
link: https://music.apple.com/us/artist/dylan-ward/1611048240
