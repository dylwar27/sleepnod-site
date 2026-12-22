#!/usr/bin/env python3
"""Pull the works list from the Sleep Nod vault into works.json.

The vault stays the source. This script only reads it. It reads the five
works pages of the publish vault (Live Works, Dance for Film, Collaborations,
Music and Sound, Writing) and the timeline block on About, and writes one
list: title, year, kind, description and links for each work.

  python3 pull-works.py                 # vault at ../sleep-nod
  python3 pull-works.py --vault PATH    # vault somewhere else

works.json is committed so the site can build where the vault is not
present. Regenerate rather than hand-edit; edit the vault.

Rules, in short:
  - A work is an entry on a page: **Title** (year). Role. Description.
  - The page decides the kind. A work on two pages keeps the first.
  - The year is the page's year. If the page gives none, the About timeline's.
  - A work that is only in the About timeline is kept, with the timeline's text.
  - Links are the entry's own: the Vimeo player or link, Spotify, Amazon, Substack.
  - If a works page or About is missing, or has no works in it, nothing is written.
    works.json stays as it was, so a half-saved vault page cannot strip the site.

The notes it prints (years that differ, works on two pages) are for the editor.
They are not written to works.json.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_VAULT = os.path.normpath(os.path.join(HERE, '..', 'sleep-nod'))
OUT = os.path.join(HERE, 'works.json')

# Page name -> kind, in the order pages are read. First page wins a duplicate.
PAGES = [
    ('Live Works', 'Live'),
    ('Dance for Film', 'Film'),
    ('Collaborations', 'Collaboration'),
    ('Music and Sound', 'Music'),
    ('Writing', 'Writing'),
]
KIND_OF_PAGE = dict(PAGES)
KIND_ORDER = [k for _, k in PAGES]
TIMELINE_PAGE = 'About'

# **Title** (year). Role. Description.
# With a year in the brackets, these are read too: a list marker in front, a comma after the
# brackets, the full stop inside the bold. Without a year only the plain form counts, so a
# bold credit line or a bold lead-in to a paragraph is not taken for a work.
# Under a work, two kinds of line stay with that work and never start a new one:
# a bold label that ends in a colon ("**Cast:** two names"), and a bullet.
ENTRY = re.compile(r'^(?:[-*+]\s+)?\*\*(?P<title>.+?)\*\*(?:\s*\((?P<when>[^)]*)\))?(?P<end>[.,]?)(?:\s+(?P<rest>.*))?$')
YEAR = re.compile(r'\b(?:19|20)\d{2}\b')
POINTER = re.compile(r'\s*→\s*\[\[([^\]|]+)(?:\|[^\]]*)?\]\]\s*$')
MD_LINK = re.compile(r'\[([^\]]*)\]\((https?://[^)\s]+)\)')
BARE_URL = re.compile(r'<?(https?://(?:[^\s<>()\[\]]|\([^\s<>()]*\))+)>?')
# A short word in front of a link, as in "Watch: [vimeo.com/1](https://vimeo.com/1)".
# It counts only when the link goes to a place a work lives (Vimeo, Spotify, Amazon and so on),
# so a credit such as "Music: [a name](https://their-site.example)" stays in the description.
LINK_LABEL = re.compile(
    r'^(?:watch|video|full video|trailer|excerpt|listen|stream|read|buy|link|links'
    r'|vimeo|youtube|spotify|bandcamp|apple music|tidal|amazon|substack)\s*:\s+', re.I)
BOLD_LABEL = re.compile(r'^\*\*[^*]+(?::\*\*|\*\*:)')   # **Cast:** or **Cast**:
# "*New Film* (2021). Director." under a work: a title, a year and a full stop, but not in bold.
NOT_BOLD = re.compile(r'^(?:\*[^*]+\*|_{1,2}[^_]+_{1,2})\s*\([^)]*\b(?:19|20)\d{2}\b[^)]*\)\.(?:\s|$)')
LEFT_BLANK = re.compile(r'\[[A-Z]{2,}[^\]\n]*\](?!\()')   # [PUBLISHER]: a blank still in the vault's own text
BLOCK_TAG = re.compile(r'<\s*/?\s*(?:br|p|div|li|ul|ol|h[1-6]|tr|td|blockquote)\b[^>]*>', re.I)
# An unlisted Vimeo video needs the second part of its address: vimeo.com/123/abc123, or ?h=abc123 on a player.
VIMEO_PLAYER = re.compile(r'''player\.vimeo\.com/video/(\d+)(?:\?[^"'\s>]*?\bh=([0-9a-f]+))?''')
VIMEO_URL = re.compile(r'^https?://(?:www\.)?vimeo\.com/(\d+)(?:/([0-9a-f]{6,})(?=[/?#]|$))?')
YOUTUBE_PLAYER = re.compile(r'youtube(?:-nocookie)?\.com/embed/([\w-]+)')
LINK_PRIORITY = ['vimeo', 'youtube', 'spotify', 'bandcamp', 'apple', 'tidal', 'amazon', 'substack', 'other']


def norm(title):
    """Same rule as the vault's build-lenses.py: drop parentheticals, case, a leading 'the', punctuation."""
    t = re.sub(r'\([^)]*\)', '', str(title)).lower().strip()
    t = re.sub(r'^the ', '', t)
    return re.sub(r'[^a-z0-9]', '', t)


def brackets(title):
    """What a title holds in brackets: 'Untitled (Kim Lusk)' -> 'kimlusk'."""
    return re.sub(r'[^a-z0-9]', '', ' '.join(re.findall(r'\(([^)]*)\)', str(title))).lower())


def key_for(works, title, page='', pointer=''):
    """(key, is_new). Two titles are one work when norm() agrees: "Whyers" and "Whyers (Aaron Sarles)".
    They stay apart when both carry brackets and the brackets differ, when both sit on the same page
    under different titles, and when two works already share the name and this title is neither of them.
    page is the works page being read. pointer is the page a timeline entry points to."""
    base, mine = norm(title), brackets(title)
    longer = base + '|' + (mine or 'plain')
    same = squash(title).lower()
    family = [k for k in works if k == base or k.startswith(base + '|')]
    for k in family:
        if squash(works[k]['title']).lower() == same:
            if page and (works[k]['page'] == page or page in works[k]['also_on']):
                n = 2   # the same title a second time on the page being read: a second work, not the first one again
                while '%s|%d' % (longer, n) in works:
                    n += 1
                return '%s|%d' % (longer, n), True
            return k, False
    if longer in works:
        return longer, False
    if not family:
        return base, True

    def clash(k):
        theirs = brackets(works[k]['title'])
        return bool(mine and theirs and mine != theirs)

    if len(family) == 1:
        first = works[family[0]]
        if clash(family[0]) or (page and first['page'] == page):
            return longer, True
        return family[0], False
    # Two or more works share this name. Only the page a timeline entry points to can still pick one.
    fits = [k for k in family if not clash(k) and pointer and (works[k]['page'] == pointer or pointer in works[k]['also_on'])]
    if len(fits) == 1:
        return fits[0], False
    return longer, True


def squash(s):
    return re.sub(r'\s+', ' ', s or '').strip()


def strip_comments(text):
    text = re.sub(r'%%.*?%%', '', text, flags=re.S)
    return re.sub(r'<!--.*?-->', '', text, flags=re.S)


def clean(text):
    """Obsidian markup the site cannot show: embeds and pictures go, [[links]] keep their words, HTML tags go."""
    out = re.sub(r'!\[\[[^\]]*\]\]', '', text)
    out = re.sub(r'!\[[^\]]*\]\([^)]*\)', '', out)
    out = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', out)
    out = BLOCK_TAG.sub(' ', out)   # a space, so <br> does not join two words
    return re.sub(r'</?[A-Za-z][^>]*>', '', out)


def link_type(url):
    host = re.sub(r'^https?://', '', url).split('/')[0].lower()
    if host.endswith('vimeo.com'):
        return 'vimeo'
    if host.endswith('youtube.com') or host.endswith('youtu.be'):
        return 'youtube'
    if host.endswith('spotify.com'):
        return 'spotify'
    if host.endswith('bandcamp.com'):
        return 'bandcamp'
    if host.endswith('music.apple.com'):
        return 'apple'
    if host.endswith('tidal.com'):
        return 'tidal'
    if host == 'a.co' or re.search(r'(^|\.)amazon\.[a-z.]+$', host):
        return 'amazon'
    if host.endswith('substack.com'):
        return 'substack'
    return 'other'


def add_link(entry, url):
    m = VIMEO_URL.match(url)
    if m:
        video, secret = m.group(1), m.group(2)
        url = 'https://vimeo.com/' + video + ('/' + secret if secret else '')
        for l in entry['links']:
            same = VIMEO_URL.match(l['url'])
            if same and same.group(1) == video:
                if secret and not same.group(2):
                    l['url'] = url   # the same video, now with the part an unlisted video needs
                return
    if not any(l['url'] == url for l in entry['links']):
        entry['links'].append({'type': link_type(url), 'url': url})


def link_line(line):
    """The addresses on a line that holds links and nothing else, or None when the line has words too."""
    body = re.sub(r'<iframe.*?</iframe>', '', line)
    body = re.sub(r'^\*\*([^*]+?)(:?)\*\*(:?)(?=\s)', r'\1\2\3', body)   # **Watch:** reads as Watch:
    label = LINK_LABEL.match(body)
    if label:
        body = body[label.end():]
    urls = [url for _, url in MD_LINK.findall(body)]
    rest = MD_LINK.sub('', body)
    urls += [url.rstrip('.,;:!?') for url in BARE_URL.findall(rest)]
    rest = BARE_URL.sub('', rest)
    if re.sub(r'[\s·|,]+', '', rest):
        return None
    if label and any(link_type(url) == 'other' for url in urls):
        return None
    return urls


def read_entry(line):
    """(title, when, rest) if the line is written as a work, else None."""
    m = ENTRY.match(line)
    if not m:
        return None
    title, when, rest = m.group('title').strip(), (m.group('when') or '').strip(), m.group('rest') or ''
    if YEAR.search(when):
        # A year in the brackets settles it. Forgive a full stop typed inside the bold.
        if not m.group('end') and title.endswith('.') and not title.endswith('..'):
            title = title[:-1]
        return title, when, rest
    if m.group('end') == '.' and not re.match(r'^[-*+]\s', line):
        return title, when, rest   # the plain form: **Title**. Role. Description.
    return None


def parse_entries(text, notes=None, page=''):
    """Entries of one page, in page order."""
    notes = notes if notes is not None else []
    entries = []
    cur = None
    lost = None   # where in notes the last "Not read" line sits, while the lines under it are still being passed over
    year_heading, year_level = '', 0
    for raw in strip_comments(text).splitlines():
        line = raw.strip()
        if not line:
            continue
        h = re.match(r'^(#{1,6})\s+(.*?)\s*$', line)
        if h:
            cur, lost = None, None
            level, words = len(h.group(1)), h.group(2)
            if words.strip().lower() == 'related':
                break
            y = re.match(r'^(\d{4})\b', words)
            if y:
                year_heading, year_level = y.group(1), level
            elif level <= year_level:
                year_heading, year_level = '', 0   # a heading under a year heading keeps that year
            continue
        if re.match(r'^(-{3,}|\*{3,}|_{3,})$', line):
            cur, lost = None, None
            continue
        bulleted = bool(re.match(r'^[-*+]\s', line))
        indent = len(raw) - len(raw.lstrip(' \t'))
        entry = read_entry(line)
        if entry and bulleted and cur is not None and (not cur['bulleted'] or indent > cur['indent']):
            # A bullet under a work is a detail of that work, such as a showing. It does not start a new work.
            notes.append('Not read, on %s: "%s". It is a bullet under "%s", so it is not listed as a work. If it is one, take the bullet off.'
                         % (page or 'a page', line[:60], cur['title']))
            entry = None
        if entry:
            lost = None
            title, when, rest = entry
            year = YEAR.search(when)
            if when and not year:
                # brackets with no year in them belong to the title
                title, when = '%s (%s)' % (title, when), ''
            pointer = ''
            p = POINTER.search(rest)
            if p:
                pointer, rest = p.group(1).strip(), rest[:p.start()]
            shown = clean(rest)
            cur = {
                'title': squash(title),
                'when': when,
                'year': year.group(0) if year else year_heading,
                'text': squash(shown),
                'links': [],
                'pointer': pointer,
                'lost_markup': shown != rest,
                'bulleted': bulleted,
                'indent': indent,
                'dropped': 0,
            }
            entries.append(cur)
            continue
        if (bulleted and (cur is None or (cur['bulleted'] and indent <= cur['indent']))
                and read_entry(re.sub(r'^[-*+]\s+', '', line))):
            # A bullet written like a work, with no year. It may be a work or a credit line, so it is not listed.
            lost = len(notes)
            notes.append('Not read, on %s: "%s". If it is a work, give it its year or take the bullet off.'
                         % (page or 'a page', line[:60]))
            cur = None
            continue
        if line.startswith('**') and not (BOLD_LABEL.match(line) and cur is not None):
            # Bold at the start of a line, but not written as a work and not a label of the work above.
            # It may be a new work typed another way, so it and the lines under it stay out of the work above.
            lost = None
            if cur is not None or entries:
                lost = len(notes)
                notes.append('Not read, on %s: "%s". A work is written as **Title** (year). Role. Description.'
                             % (page or 'a page', line[:60]))
            cur = None
            continue
        if cur is None:
            if lost is not None and (VIMEO_PLAYER.search(line) or YOUTUBE_PLAYER.search(line) or link_line(line)):
                notes[lost] += ' The link under it was left out as well.'
                lost = None
            continue
        for video, secret in VIMEO_PLAYER.findall(line):
            add_link(cur, 'https://vimeo.com/' + video + ('/' + secret if secret else ''))
        for video in YOUTUBE_PLAYER.findall(line):
            add_link(cur, 'https://www.youtube.com/watch?v=' + video)
        urls = link_line(line)
        if urls is not None:
            for url in urls:
                add_link(cur, url)
        elif NOT_BOLD.match(line):
            # Most likely a work whose title is not in bold. Keep it, and the link under it, out of the work above.
            lost = len(notes)
            notes.append('Not read, on %s: "%s". It looks like a work, but its title is not in bold: **Title** (year). Role. Description.'
                         % (page or 'a page', line[:60]))
            cur = None
        elif line.startswith('<') and not line.lower().startswith('<iframe'):
            # HTML that is not a player: keep its words
            hrefs = re.findall(r'''<a\s[^>]*href=["']([^"']+)["']''', line, flags=re.I)
            shown = clean(line).strip()
            if hrefs and all(link_type(h) != 'other' for h in hrefs):
                for h in hrefs:
                    add_link(cur, h)   # an HTML link to a video or an album is a link line
            elif VIMEO_PLAYER.search(line) or YOUTUBE_PLAYER.search(line):
                pass                   # a player inside a <div>: its link is already taken above
            elif shown and '<' not in shown and '>' not in shown:
                cur['lost_markup'] = True
                cur['text'] = squash(cur['text'] + ' ' + shown)
        elif line.startswith(('- ', '* ', '+ ', '>')):
            cur['dropped'] += 0 if entry_like(line) else 1   # a bullet written like a work already has its own note
        elif not line.startswith(('<', '→')):
            # a second paragraph under the same entry
            shown = clean(line)
            cur['lost_markup'] = cur['lost_markup'] or shown != line
            cur['text'] = squash(cur['text'] + ' ' + shown)
    for e in entries:
        del e['bulleted'], e['indent']
        dropped = e.pop('dropped')
        if dropped:
            notes.append('Left off the site: %d bullet or quote line%s under "%s"%s. The site shows a work\'s paragraphs and its links only.'
                         % (dropped, '' if dropped == 1 else 's', e['title'], ' on ' + page if page else ''))
        if e.pop('lost_markup'):
            notes.append('Markup left out of "%s"%s: the site cannot show an embed, a [[link]] or HTML, so the words are kept and the rest is dropped.'
                         % (e['title'], ' on ' + page if page else ''))
    return entries


def entry_like(line):
    return read_entry(line) is not None


def timeline_block(text):
    m = re.search(r'%%\s*timeline:start\s*%%(.*?)%%\s*timeline:end\s*%%', text, flags=re.S)
    return m.group(1) if m else ''


def read(vault, page):
    path = os.path.join(vault, page + '.md')
    if not os.path.exists(path):
        return None
    with open(path, encoding='utf-8') as f:
        return f.read()


def pull(vault):
    """Return (works, notes). Raises SystemExit, before anything is written, if the vault or one of its works pages is not there."""
    if not os.path.isdir(vault):
        raise SystemExit('pull-works: no vault at %s. Pass --vault PATH, or set SLEEPNOD_VAULT.' % vault)
    works, notes = {}, []
    for page_index, (page, kind) in enumerate(PAGES):
        text = read(vault, page)
        entries = parse_entries(text, notes, page) if text is not None else []
        if not entries:
            # A page that is gone, renamed or half-saved would take its works' links off the site. Stop instead.
            raise SystemExit('pull-works: %s.md %s. works.json is left as it was. Looked in %s'
                             % (page, 'is not in the vault' if text is None else 'has no works in it', vault))
        for i, e in enumerate(entries):
            if not norm(e['title']):
                continue
            key, new = key_for(works, e['title'], page)
            if not new:
                first = works[key]
                first['also_on'].append(page)
                if squash(first['title']).lower() != squash(e['title']).lower():
                    notes.append('Taken as one work: "%s" on %s and "%s" on %s. The site shows the first title. '
                                 'If they are two works, give each title its own words in brackets.'
                                 % (first['title'], first['page'], e['title'], page))
                for l in e['links']:
                    add_link(first, l['url'])
                continue
            if key != norm(e['title']):
                other = works[norm(e['title'])]['title']
                if squash(other).lower() == squash(e['title']).lower():
                    notes.append('Two works on %s are both called "%s". Both are listed.' % (page, e['title']))
                else:
                    notes.append('Two works share a name once the brackets are dropped: "%s" and "%s". Both are listed.' % (other, e['title']))
            e.update(kind=kind, page=page, order=[page_index, i], also_on=[])
            works[key] = e

    about = read(vault, TIMELINE_PAGE)
    in_timeline = set()
    timeline = parse_entries(timeline_block(about), notes, 'the About timeline') if about is not None else []
    if not timeline:
        # The timeline gives some works their year, and one or two their only entry. Without it the list would shrink.
        raise SystemExit('pull-works: %s.md %s. works.json is left as it was. Looked in %s'
                         % (TIMELINE_PAGE, 'is not in the vault' if about is None else
                            'has no timeline in it (the works between "timeline:start" and "timeline:end")', vault))
    for i, e in enumerate(timeline):
        if not norm(e['title']):
            continue
        key, new = key_for(works, e['title'], pointer=e['pointer'])
        in_timeline.add(key)
        if not new:
            w = works[key]
            if not w['year'] and e['year']:
                w['year'] = e['year']
            elif w['year'] and e['year'] and w['year'] != e['year']:
                notes.append('Year differs: "%s" is %s on %s and %s in the About timeline. The site uses %s.'
                             % (w['title'], w['year'], w['page'], e['year'], w['year']))
            if squash(w['text']) != squash(e['text']) and not w['also_on']:
                w['timeline_text_differs'] = True
            continue
        kind = KIND_OF_PAGE.get(e['pointer'])
        if not kind:
            notes.append('Left out: "%s" is only in the About timeline and points to no works page.' % e['title'])
            continue
        notes.append('Only in the About timeline, with no entry on %s: "%s" (%s). It is listed, %s.'
                     % (e['pointer'], e['title'], e['year'] or 'no year',
                        'with its link from the timeline' if e['links'] else 'with no link'))
        e.update(kind=kind, page=TIMELINE_PAGE, order=[len(PAGES), i], also_on=[])
        works[key] = e

    out = []
    for key, w in works.items():
        if key not in in_timeline:
            notes.append('On %s but not in the About timeline: "%s".' % (w['page'], w['title']))
        if w['also_on']:
            notes.append('On two pages: "%s" is on %s and %s. The site lists it once, as %s.'
                         % (w['title'], w['page'], ', '.join(w['also_on']), w['kind']))
        if not w['year']:
            notes.append('No year: "%s". It is listed last, as n.d.' % w['title'])
        left = LEFT_BLANK.search(w['text']) or LEFT_BLANK.search(w['title'])
        if left:
            notes.append('A blank is still in the vault text of "%s" on %s: %s. The site shows it as written.'
                         % (w['title'], w['page'], left.group(0)))
        w['links'].sort(key=lambda l: LINK_PRIORITY.index(l['type']))
        item = {'title': w['title'], 'year': w['year'], 'kind': w['kind'], 'text': w['text'],
                'links': w['links'], 'page': w['page'], '_order': w['order']}
        if w['when'] and w['when'] != w['year']:
            item['when'] = w['when']
        out.append(item)
    differs = sorted(w['title'] for w in works.values() if w.get('timeline_text_differs'))
    if differs:
        notes.append('Wording differs between the works page and the About timeline for %d works. The site uses the works page: %s.'
                     % (len(differs), '; '.join(differs)))

    def sort_key(w):
        year = -int(w['year']) if w['year'].isdigit() else 1
        return (year, KIND_ORDER.index(w['kind']), w['_order'])
    out.sort(key=sort_key)
    for w in out:
        del w['_order']
    return out, notes


def render(works):
    data = {
        'about': 'Pulled from the Sleep Nod vault by pull-works.py. Do not edit by hand; edit the vault and pull again.',
        'works': works,
    }
    return json.dumps(data, indent=2, ensure_ascii=False) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser(description='Pull the works list from the Sleep Nod vault into works.json.')
    ap.add_argument('--vault', default=os.environ.get('SLEEPNOD_VAULT') or DEFAULT_VAULT,
                    help='folder that holds Live Works.md and the other pages (default: ../sleep-nod)')
    ap.add_argument('--quiet', action='store_true', help='print nothing unless something changed or went wrong')
    args = ap.parse_args(argv)
    works, notes = pull(os.path.abspath(os.path.expanduser(args.vault)))
    new = render(works)
    old = None
    if os.path.exists(OUT):
        with open(OUT, encoding='utf-8') as f:
            old = f.read()
    changed = new != old
    if changed:
        with open(OUT, 'w', encoding='utf-8') as f:
            f.write(new)
    if changed or not args.quiet:
        print('%d works %s works.json' % (len(works), 'written to' if changed else 'already in'))
        for n in notes:
            print('  - ' + n)
    return 0


if __name__ == '__main__':
    sys.exit(main())
