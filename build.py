#!/usr/bin/env python3
"""Build sleep-nod.com.

  python3 build.py            the site as it will publish, into _site/
  python3 build.py --draft    the draft view into _site/: blanks and empty pictures shown
  python3 build.py --check    write nothing; list the blanks still open and anything that looks wrong

Words come from language.md. Works come from works.json, which pull-works.py
writes from the vault. Layout comes from static/. Standard library only, so it
runs the same on this Mac and in the GitHub Action that publishes the site.
"""
import argparse
import html
import json
import os
import re
import shutil
import sys
import tempfile
from urllib.parse import quote, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
LANGUAGE = os.path.join(HERE, 'language.md')
WORKS = os.path.join(HERE, 'works.json')
STATIC = os.path.join(HERE, 'static')
IMAGES = os.path.join(HERE, 'images')
OUT = os.path.join(HERE, '_site')

# Every label name language.md may use. A "name: text" line with any other name is running text.
KEYS = {
    'name', 'address', 'share picture', 'support button', 'support link', 'sponsor line', 'empty pictures',
    'home', 'now', 'works', 'store', 'about',
    'link', 'link label', 'headline', 'image', 'alt', 'caption', 'label', 'title',
    'when', 'highlight', 'where', 'button', 'line',
    'filter name', 'all', 'live', 'film', 'collaboration', 'collaborations', 'music', 'writing',
    'no year', 'count', 'more', 'end',
    'vimeo', 'youtube', 'spotify', 'bandcamp', 'apple', 'tidal', 'amazon', 'substack', 'other',
    'note', 'cover', 'details',
}
FIELD = re.compile(r'^(?:[-*]\s+)?([a-z](?:[a-z ]{0,28}[a-z])?):(?:\s+(.*))?$')
LOOSE_FIELD = re.compile(r'^(?:[-*]\s+)?([A-Za-z][A-Za-z ]{0,29}?)\s*:\s*(.*)$')   # "Link:", "when :", "link:https://..."
# Label names that also start ordinary sentences ("Note: doors at 7"). Typed with a capital,
# they are flagged only when what follows reads like a label's text, not like a sentence.
EVERYDAY = {
    'name', 'address', 'headline', 'image', 'caption', 'cover',
    'home', 'now', 'works', 'store', 'about', 'label', 'title', 'when', 'where', 'button', 'line',
    'all', 'live', 'film', 'collaboration', 'collaborations', 'music', 'writing', 'count', 'more', 'end',
    'vimeo', 'youtube', 'spotify', 'bandcamp', 'apple', 'tidal', 'amazon', 'substack', 'other', 'note', 'details',
}
VALUE_LIKE = re.compile(r'^(?:$|https?://|mailto:|#\S*$|\S+\.(?:jpe?g|png|webp|gif|svg|avif)$)', re.I)   # nothing, an address, a picture file


def slipped_label(typed, value):
    """The label a line was probably meant to be, or ''. typed is the name as written, before the colon."""
    key = ' '.join(typed.lower().split())
    if key not in KEYS:
        return ''
    if typed == key or key not in EVERYDAY:
        return key   # all lowercase, so the slip is in the spacing; or a name no sentence starts with
    if VALUE_LIKE.match(value) or BLANK.match(value):
        return key
    if key == 'when' and re.search(r'\d', value):
        return key
    return ''
# [VENUE], [CAPTION: work, place, year], and all-capitals ones that start another way: [A VENUE], [1 LINE ABOUT IT]
BLANK = re.compile(r'\[(?:[A-Z]{2,}[^\]\n]*|(?=[^\]\n]*[A-Z]{3})[^\]\na-z]+)\](?!\()')
DEAD_LINK = re.compile(r'\[[^\]\n]+\]\(\s*#?\s*\)')   # [Tickets](#): a link still to come counts as a blank
LINK = re.compile(r'\[([^\]\n]+)\]\(((?:https?://|mailto:|#|\./|\.\./)(?:[^()\s]|\([^()\s]*\))*)\)')
ODD_LINK = re.compile(r'\[[^\]\n]+\]\((?!https?://|mailto:|#|\./|\.\./)[^)\n]*\)')

KINDS = [('live', 'Live'), ('film', 'Film'), ('collaboration', 'Collaboration'), ('music', 'Music'), ('writing', 'Writing')]
KIND_SLUG = {name: slug for slug, name in KINDS}
LINK_WORDS = {   # used when language.md gives no label for that kind of link
    'vimeo': 'Watch on Vimeo', 'youtube': 'Watch on YouTube', 'spotify': 'Listen on Spotify',
    'bandcamp': 'Listen on Bandcamp', 'apple': 'Listen on Apple Music', 'tidal': 'Listen on Tidal',
    'amazon': 'Buy the book', 'substack': 'Read on Substack', 'other': 'Open the link',
}
# Old Obsidian Publish addresses, and where each one goes now.
OLD_PAGES = {
    'Home': './',
    'About': './#about',
    'Live Works': 'works/?kind=live',
    'Dance for Film': 'works/?kind=film',
    'Collaborations': 'works/?kind=collaboration',
    'Music and Sound': 'works/?kind=music',
    'Writing': 'works/?kind=writing',
}
BIG_IMAGE = 700 * 1024
STEP = 12   # works shown at first, and added by each "more"


class BuildError(Exception):
    pass


def esc(s):
    return html.escape(str(s).replace('\x00', ''), quote=True)


def inline(s):
    """Escape, then *italic*, **bold** and [text](link)."""
    def emphasis(t):
        t = re.sub(r'\*\*(?!\s)(.+?)(?<!\s)\*\*', r'<strong>\1</strong>', t)
        return re.sub(r'(?<![\w*])\*(?![\s*])(.+?)(?<![\s*])\*(?![\w*])', r'<em>\1</em>', t)

    links = []

    def hold(m):   # set each link aside, so the italic and bold rules never reach inside an address
        links.append('<a href="%s">%s</a>' % (m.group(2).replace('"', '%22'), emphasis(m.group(1))))
        return '\x00%d\x00' % (len(links) - 1)
    out = LINK.sub(hold, html.escape(s.replace('\x00', ''), quote=False))
    return re.sub(r'\x00(\d+)\x00', lambda m: links[int(m.group(1))], emphasis(out))


def blank(value):
    """True when the words still hold a blank: [VENUE], or a link with nowhere to go yet."""
    return bool(BLANK.search(value or '') or DEAD_LINK.search(value or ''))


def host(address):
    """The host of an address, without a leading www."""
    h = urlparse(address).netloc.lower()
    return h[4:] if h.startswith('www.') else h


def norm(title):
    """Same rule as the vault's build-lenses.py and pull-works.py."""
    t = re.sub(r'\([^)]*\)', '', str(title)).lower().strip()
    t = re.sub(r'^the ', '', t)
    return re.sub(r'[^a-z0-9]', '', t)


def split_role(text):
    """'Role. Description.' -> ('Role.', 'Description.')"""
    m = re.match(r'^(.*?[.!?])\s+(.*)$', text)
    return (m.group(1), m.group(2)) if m else (text, '')


ABBREVIATIONS = {'st', 'dr', 'mr', 'mrs', 'ms', 'vs', 'jr', 'sr', 'no', 'inc', 'co', 'ltd', 'etc', 'ca', 'feat', 'prof', 'mt', 'ft'}


def first_sentence(s):
    for m in re.finditer(r'[.!?]["”’)\]*_]*\s+(?=["“‘(\[*_]*[A-Z0-9])', s):
        before = re.findall(r'[A-Za-z]+$', s[:m.start()])
        word = before[0] if before else ''
        if s[m.start()] == '.' and (word.lower() in ABBREVIATIONS or (len(word) == 1 and word.isupper())):
            continue
        return s[:m.end()].rstrip()
    return s


# ---------- language.md ----------

class Node:
    def __init__(self, title='', level=0, line=0):
        self.title, self.level, self.line = title, level, line
        self.fields = {}      # name -> (text, line)
        self.paras = []       # (text, line)
        self.children = []
        self.used = set()
        self.seen = False
        self.paras_seen = False

    def child(self, title):
        for c in self.children:
            if c.title.lower() == title.lower():
                c.seen = True
                return c
        return None

    def items(self):
        for c in self.children:
            c.seen = True
        return list(self.children)

    def get(self, key):
        self.used.add(key)
        return self.fields.get(key, ('', 0))[0]


def parse_language(text):
    """Headings make a tree. Under a heading: 'name: text' labels and paragraphs."""
    def keep_lines(m):
        return '\n' * m.group(0).count('\n')
    text = re.sub(r'%%.*?%%', keep_lines, text, flags=re.S)
    text = re.sub(r'<!--.*?-->', keep_lines, text, flags=re.S)
    root = Node('language.md', 0, 0)
    root.seen = True
    stack, para, problems = [root], None, []

    def flush():
        nonlocal para
        if para:
            stack[-1].paras.append((' '.join(para[0]), para[1]))
        para = None

    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith('>'):
            flush()
            continue
        h = re.match(r'^(#{1,6})\s+(.+?)\s*#*$', line)
        if h:
            flush()
            level = len(h.group(1))
            while stack[-1].level >= level:
                stack.pop()
            node = Node(h.group(2).strip(), level, n)
            stack[-1].children.append(node)
            stack.append(node)
            continue
        f = FIELD.match(line)
        if f and f.group(1) in KEYS:
            flush()
            key, value = f.group(1), (f.group(2) or '').strip()
            if key in stack[-1].fields:
                problems.append('line %d: "%s:" is written twice under "%s". The site uses the second.' % (n, key, stack[-1].title))
            stack[-1].fields[key] = (value, n)
            continue
        if f and not line.startswith(('-', '*')):
            problems.append('line %d: "%s:" looks like a label, but the site has no label by that name. It is treated as running text.' % (n, f.group(1)))
        elif not f:
            loose = LOOSE_FIELD.match(line)
            key = slipped_label(loose.group(1), loose.group(2).strip()) if loose else ''
            if key:
                typed = line[loose.start(1):line.index(':', loose.end(1)) + 1]
                problems.append('line %d: "%s" looks like the label "%s:". Write the name in lowercase, then the colon, then a space. As typed, it is running text.'
                                % (n, typed, key))
        if para is None:
            para = ([line], n)
        else:
            para[0].append(line)
    flush()
    return root, problems


# ---------- one build ----------

class Site:
    def __init__(self, draft=False, deployed_at='', language=None, works=None):
        language, works = language or LANGUAGE, works or WORKS
        self.draft = draft
        self.opens = []      # blanks still to fill
        self.warnings = []   # things that look wrong
        self.images = set()  # files under images/ the pages use
        self.notes = []      # said once at the end of a build
        if not os.path.exists(language):
            raise BuildError('language.md is missing.')
        with open(language, encoding='utf-8') as f:
            self.doc, problems = parse_language(f.read())
        self.warnings += ['language.md ' + p for p in problems]
        if self.doc.paras:
            self.warnings.append('language.md line %d: text above the first heading is not shown.' % self.doc.paras[0][1])
        self.doc.paras_seen = True
        if not os.path.exists(works):
            raise BuildError('works.json is missing. Run: python3 pull-works.py')
        try:
            with open(works, encoding='utf-8') as f:
                self.works = json.load(f)['works']
        except (ValueError, KeyError, TypeError) as e:
            raise BuildError('works.json could not be read (%s). Run: python3 pull-works.py' % e)
        self.by_key, self.by_title = {}, {}
        for w in self.works:
            w['role'], w['desc'] = split_role(w.get('text', ''))
            self.by_key.setdefault(norm(w['title']), w)
            self.by_title.setdefault(w['title'].strip().lower(), w)

        site = self.section('Site')
        self.name = self.text(site.get('name'), 'Site › name') or 'Sleep Nod'
        self.address = (site.get('address') or 'https://sleep-nod.com').rstrip('/')
        if not re.match(r'^https?://[^/]', self.address):
            self.warnings.append('Site › address: "%s" should start with https://' % self.address)
            self.address = 'https://' + self.address.split('://')[-1]
        self.hide_empty = (site.get('empty pictures') or 'hide').strip().lower() != 'show'
        self.support_label = self.text(site.get('support button'), 'Site › support button')
        self.support_link = self.url(site.get('support link'), 'Site › support link')
        self.sponsor = self.text(site.get('sponsor line'), 'Site › sponsor line')
        self.share = self.image(site.get('share picture'), 'x', 'Site › share picture')
        menu = site.child('Menu') or Node()
        self.menu = {k: self.text(menu.get(k), 'Site › Menu › ' + k) or k.capitalize() for k in ('home', 'now', 'works', 'store', 'about')}
        footer = site.child('Footer links') or Node()
        self.footer_links = []
        for item in footer.items():
            where = 'Site › Footer links › ' + item.title
            title = self.text(item.title, where)
            href = self.url(item.get('link'), where)
            if title and href:
                self.footer_links.append((title, href))
        self.list = (self.section('Works').child('List')) or Node()
        self.kind_label = {name: name for _, name in KINDS}
        self.kind_label['Collaboration'] = self.word('collaboration', 'Collaboration')
        for kind in ('Live', 'Film', 'Music', 'Writing'):   # the same word as on the filter button
            self.kind_label[kind] = self.word(kind.lower(), kind)
        self.no_year = self.word('no year', 'n.d.')

        # Where the build will be served. A preview address must stay out of search engines.
        self.noindex = draft
        self.base_path = '/'
        if deployed_at:
            there = urlparse(deployed_at)
            if there.scheme not in ('http', 'https') or not there.netloc:
                raise BuildError('--deployed-at needs a full address that starts with https://. It got "%s".' % deployed_at)
            self.base_path = (there.path.rstrip('/') or '') + '/'
            if host(deployed_at) != host(self.address):
                if not there.netloc.lower().endswith('.github.io') and not there.path.strip('/'):
                    # A domain of its own, at its top level: this is the real site under an address language.md does not name.
                    raise BuildError('This build is to be served at %s, but "address:" in language.md says %s. '
                                     'Make the two agree, then build again.' % (there.netloc, urlparse(self.address).netloc or 'nothing'))
                self.noindex = True
                self.notes.append('Preview build: it will be served at %s, and the site\'s own address is %s. '
                                  'The pages tell search engines to stay away, and no sitemap is written.'
                                  % (there.netloc, urlparse(self.address).netloc))
        self.show_support = bool(self.support_label and (self.support_link or self.draft))
        home = self.doc.child('Home')
        # Where a Support button goes: to the Support section on the home page when there is one, else straight to the link.
        self.support_on_home = bool(self.show_support and home is not None and home.child('Support') is not None)

    # --- reading language.md ---
    def section(self, title):
        node = self.doc.child(title)
        if node is None:
            raise BuildError('language.md has no "# %s" heading. The site needs it; headings with # and ## keep their names.' % title)
        return node

    def text(self, value, where):
        """A line of words. A line with a blank in it is held back from the published site."""
        value = (value or '').strip()
        if blank(value):
            self.opens.append('%s: %s' % (where, value))
            return value if self.draft else ''
        if value and ODD_LINK.search(value):
            self.warnings.append('%s: a link in "%s" does not start with https://, so it shows as typed.' % (where, value[:70]))
        return value

    def word(self, key, default):
        """One of the words around the works list, from Works › List."""
        return self.text(self.list.get(key), 'Works › List › ' + key) or default

    def url(self, value, where):
        value = (value or '').strip()
        if not value:
            return ''
        if BLANK.search(value) or value == '#':
            self.opens.append('%s: %s' % (where, value))
            return ''
        if not re.match(r'^(https?://|mailto:|#|\./|\.\./)', value):
            self.warnings.append('%s: "%s" is not a full link. It should start with https://' % (where, value))
            return ''
        return value

    def paras(self, node, where):
        """Paragraphs under a heading -> [(html, is_blank)]"""
        node.paras_seen = True
        out = []
        for text, _ in node.paras:
            shown = self.text(text, where)
            if shown:
                out.append((inline(shown), bool(BLANK.fullmatch(shown.strip()))))
        return out

    def image(self, name, alt, where):
        name = (name or '').strip()
        if not name or BLANK.search(name):
            return None
        rel = name[len('images/'):] if name.startswith('images/') else name
        path = os.path.normpath(os.path.join(IMAGES, rel))
        if not path.startswith(IMAGES + os.sep) or not os.path.isfile(path):
            self.warnings.append('%s: no file named "%s" in the images folder.' % (where, rel))
            return None
        typed = os.path.relpath(path, IMAGES).replace(os.sep, '/')
        real = as_spelled(IMAGES, typed)
        if real and real != typed:
            # A Mac opens the file either way. The machine that publishes the site does not.
            self.warnings.append('%s: the file is named "%s", and the line says "%s". Capitals count once the site is published. '
                                 'Write the name exactly as the file has it.' % (where, real, typed))
            return None
        alt = self.text(alt, where + ' › alt')
        if not alt:
            self.warnings.append('%s: the picture has no "alt:" line saying what is in it.' % where)
        if os.path.getsize(path) > BIG_IMAGE:
            self.warnings.append('%s: images/%s is %d KB. Export it smaller, about 2000 pixels wide, so the page loads fast.'
                                 % (where, rel, os.path.getsize(path) // 1024))
        self.images.add(rel)
        return {'src': 'images/' + quote(rel), 'alt': alt}

    def work(self, title, where):
        # The title as written wins; then the looser match, which lets "Whyers" find "Whyers (Aaron Sarles)".
        w = self.by_title.get(title.strip().lower()) or self.by_key.get(norm(title))
        if w is None:
            self.warnings.append('%s: no work titled "%s" in the vault\'s list. Check the spelling against the vault page.' % (where, title))
        return w

    def support_href(self, root):
        """Where a Support button in the page header goes."""
        if not self.show_support:
            return ''
        return root + '#support' if self.support_on_home else self.support_link

    def link_word(self, kind):
        return self.word(kind, LINK_WORDS.get(kind, LINK_WORDS['other']))

    def finish(self):
        """Anything typed in language.md that no page used."""
        def walk(node, trail):
            here = ' › '.join(trail)
            if not node.seen:
                self.warnings.append('language.md line %d: the heading "%s" is not a place on the site, so nothing under it shows.' % (node.line, node.title))
                return
            for key, (_, line) in node.fields.items():
                if key not in node.used:
                    self.warnings.append('language.md line %d: "%s:" is not used under "%s".' % (line, key, here))
            if node.paras and not node.paras_seen:
                self.warnings.append('language.md line %d: the text under "%s" is not shown; that place takes labels only.' % (node.paras[0][1], here))
            for c in node.children:
                walk(c, trail + [c.title])
        for c in self.doc.children:
            walk(c, [c.title])


# ---------- pieces of a page ----------

def figure(S, item, *, shape, colour, cls, where, eager=False):
    """A picture with its caption. Empty slots show in the draft, labelled with the item's heading."""
    img = S.image(item.get('image'), item.get('alt'), where)
    caption = S.text(item.get('caption'), where + ' › caption')
    href = S.url(item.get('link'), where + ' › link')
    label = S.text(item.get('link label'), where + ' › link label') or LINK_WORDS['other']
    if img is None:
        S.opens.append('%s: no picture yet' % where)
        if S.hide_empty and not S.draft:
            return ''
        slot = '<div class="sn-slot sn-slot--%s sn-slot--%s meta">%s</div>' % (shape, colour, esc(item.title) if S.draft else '')
    else:
        slot = ('<div class="sn-slot sn-slot--%s sn-slot--%s"><img src="{root}%s" alt="%s"%s decoding="async"></div>'
                % (shape, colour, img['src'], esc(img['alt']), '' if eager else ' loading="lazy"'))
    if href:
        cap = '<figcaption class="sn-cap sn-cap--stack">%s<a class="sn-btn sn-btn-link sn-tap" href="%s" target="_blank" rel="noopener">%s</a></figcaption>' % (
            '<span class="meta sn-muted">%s</span>' % inline(caption) if caption else '', esc(href), esc(label))
    elif caption:
        cap = '<figcaption class="meta sn-muted sn-cap">%s</figcaption>' % inline(caption)
    else:
        cap = ''
    return '<figure class="sn-fig %s">\n%s\n%s\n</figure>' % (cls, slot, cap)


def figure_pair(S, node, where, label):
    """The small upright picture and the wide one beside it."""
    if node is None:
        return ''
    figs = []
    for i, item in enumerate(node.items()):
        small = i == 0
        figs.append(figure(S, item, shape='5x6' if small else '16x9', colour='daylight' if small else 'dusk',
                           cls='sn-fig--small' if small else 'sn-fig--wide',
                           where='%s › %s %d' % (where, item.title, i + 1), eager=True))
    figs = [f for f in figs if f]
    if not figs:
        return ''
    return '<section class="sn-figs" aria-label="%s">\n%s\n</section>' % (esc(label), '\n'.join(figs))


def body_paras(paras, measure=True):
    return '\n'.join('<p class="body%s%s">%s</p>' % (' sn-measure' if measure else '', ' sn-muted' if blank else '', h)
                     for h, blank in paras)


def header(S, links, support_href, root):
    nav = '\n'.join('<a class="label sn-nav-link%s" href="%s"%s>%s</a>' % (
        ' is-current' if cur else '', esc(href), ' aria-current="page"' if cur == 'page' else '', esc(text))
        for text, href, cur in links)
    support = ''
    if S.show_support and support_href:
        support = '\n<a class="sn-btn sn-btn-link" href="%s">%s</a>' % (esc(support_href), esc(S.support_label))
    return '<header class="sn-header">\n<nav class="sn-nav" aria-label="Sections">\n%s\n</nav>%s\n</header>' % (nav, support)


def footer(S, with_sponsor):
    links = '\n'.join('<a class="label sn-footer-link" href="%s">%s</a>' % (esc(href), esc(text)) for text, href in S.footer_links)
    # The sponsor line is about giving, so it waits for the support link like the Support section does.
    note = '\n<p class="small sn-muted sn-footer-note">%s</p>' % inline(S.sponsor) if (with_sponsor and S.sponsor and S.show_support) else ''
    return ('<footer class="sn-footer">\n<div class="sn-footer-links">\n%s\n</div>%s\n'
            '<p class="wordmark-small sn-footer-mark">%s</p>\n</footer>' % (links, note, esc(S.name)))


def shell(S, *, path, root, title, description, head, main, foot, before_main='', base='', scripts=''):
    canonical = '%s/%s' % (S.address, path)
    meta = [
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        '<title>%s</title>' % esc(title),
    ]
    if base:
        meta.append('<base href="%s">' % esc(base))
    if description:
        meta.append('<meta name="description" content="%s">' % esc(description))
    if S.noindex or path == '404.html':
        meta.append('<meta name="robots" content="noindex">')
    else:
        meta.append('<link rel="canonical" href="%s">' % esc(canonical))
    meta += [
        '<meta property="og:type" content="website">',
        '<meta property="og:site_name" content="%s">' % esc(S.name),
        '<meta property="og:title" content="%s">' % esc(title),
        '<meta property="og:url" content="%s">' % esc(canonical),
    ]
    if description:
        meta.append('<meta property="og:description" content="%s">' % esc(description))
    if S.share:
        meta.append('<meta property="og:image" content="%s/%s">' % (S.address, S.share['src']))
        meta.append('<meta name="twitter:card" content="summary_large_image">')
    meta += [
        '<meta name="theme-color" content="#000000">',
        '<meta name="color-scheme" content="dark">',
        '<link rel="preload" href="{root}static/fonts/DMMono-Regular.woff2" as="font" type="font/woff2" crossorigin>',
        '<link rel="preload" href="{root}static/fonts/DMMono-Medium.woff2" as="font" type="font/woff2" crossorigin>',
        '<link rel="stylesheet" href="{root}static/tokens.css">',
        '<link rel="stylesheet" href="{root}static/components.css">',
        '<link rel="stylesheet" href="{root}static/site.css">',
    ]
    page = ('<!doctype html>\n<html lang="en">\n<head>\n%s\n</head>\n<body>\n<div class="sn-page">\n\n%s\n\n%s'
            '<main>\n\n%s\n\n</main>\n\n%s\n\n</div>\n%s</body>\n</html>\n'
            % ('\n'.join(meta), head, before_main, main, foot, scripts))
    return page.replace('{root}', root)


def plain(html_text):
    """Words only, for the page description."""
    return html.unescape(re.sub(r'<[^>]+>', '', html_text)).strip()


# ---------- pages ----------

def render_home(S):
    home = S.section('Home')
    parts = []

    hero = home.child('Hero') or Node()
    headline = S.text(hero.get('headline'), 'Home › Hero › headline')
    intro = S.paras(hero, 'Home › Hero')
    block = []
    if headline:
        block.append('<h1 class="display">%s</h1>' % inline(headline))
    if intro:
        block.append(body_paras(intro))
    if block:
        parts.append('<section class="sn-hero sn-hero--home">\n%s\n</section>' % '\n'.join(block))

    parts.append(figure_pair(S, home.child('Pictures'), 'Home › Pictures', 'Images'))

    # Now
    now = home.child('Now')
    has_now = False
    if now is not None:
        items = []
        for item in now.items():
            where = 'Home › Now › ' + item.title
            opens_before = len(S.opens)
            name = S.text(item.title, where)
            when = S.text(item.get('when'), where + ' › when')
            marked = item.get('highlight').strip().lower() in ('yes', 'y', 'true', 'on')
            paras = S.paras(item, where)
            place = S.text(item.get('where'), where + ' › where')
            href = S.url(item.get('link'), where + ' › link')
            label = S.text(item.get('link label'), where + ' › link label') or re.sub(r'^https?://', '', href).rstrip('/')
            if not name:
                continue   # the heading itself is still a blank
            if not S.draft and len(S.opens) > opens_before and not (when or paras or place or href):
                S.opens.append('%s: every line under it is still a blank, so the published site leaves the whole item out.' % where)
                continue
            inner = ['<h3 class="heading">%s</h3>' % inline(name)]
            if paras:
                inner.append(body_paras(paras))
            if place:
                inner.append('<p class="meta sn-muted">%s</p>' % inline(place))
            if href:
                inner.append('<a class="sn-btn sn-btn-link" href="%s">%s</a>' % (esc(href), esc(label)))
            # An item with no date keeps the empty date column, so its text lines up with the others.
            # With no date the item has no date line. Its text still starts where the others' does (see .sn-now-item--undated).
            date = '<p class="meta sn-now-when%s">%s</p>\n' % (' is-marked' if marked else '', inline(when)) if when else ''
            items.append('<article class="sn-now-item%s">\n%s<div class="sn-now-body%s">\n%s\n</div>\n</article>'
                         % ('' if when else ' sn-now-item--undated', date, ' sn-now-body--start' if href else '', '\n'.join(inner)))
        label = S.text(now.get('label'), 'Home › Now › label')
        title = S.text(now.get('title'), 'Home › Now › title')
        if items:
            has_now = True
            head = ''
            if label:
                head += '<p class="label sn-eyebrow">%s</p>\n' % inline(label)
            if title:
                head += '<h2 class="title sn-section-title">%s</h2>\n' % inline(title)
            parts.append('<section id="now" class="sn-band">\n<div class="sn-inner">\n%s\n%s\n</div>\n</section>' % (head, '\n\n'.join(items)))

    # Selected works
    sel = home.child('Selected works')
    if sel is not None:
        rows = []
        for item in sel.items():
            where = 'Home › Selected works › ' + item.title
            name = S.text(item.title, where)
            w = None if blank(item.title) else S.work(item.title, where)   # a row still to fill has no work to look up
            line = S.text(item.get('line'), where + ' › line')
            if item.paras:
                S.warnings.append('language.md line %d: text under "%s" in Selected works is not shown. To change the row, write it as "line: ..."' % (item.paras[0][1], item.title))
                item.paras_seen = True
            if w is None:
                continue
            text = inline(line) if line else inline(first_sentence(w['desc'] or w['role']))
            rows.append('<li class="sn-row">\n<span class="meta sn-row-year">%s</span>\n<span class="body sn-row-title">%s</span>\n'
                        '<span class="small sn-row-text">%s</span>\n<span class="label sn-row-kind">%s</span>\n</li>'
                        % (esc(w['year'] or S.no_year), inline(name), text, esc(S.kind_label[w['kind']])))
        label = S.text(sel.get('label'), 'Home › Selected works › label')
        title = S.text(sel.get('title'), 'Home › Selected works › title')
        button = S.text(sel.get('button'), 'Home › Selected works › button')
        if rows:
            head = ''
            if label:
                head += '<p class="label sn-eyebrow">%s</p>\n' % inline(label)
            if title:
                head += '<h2 class="title sn-section-title">%s</h2>\n' % inline(title)
            more = '\n<div class="sn-more">\n<a class="sn-btn" href="works/">%s</a>\n</div>' % esc(button) if button else ''
            parts.append('<section id="works">\n<div class="sn-inner">\n%s\n<ul class="sn-rows">\n%s\n</ul>\n%s\n</div>\n</section>' % (head, '\n'.join(rows), more))

    # The one wide picture
    wide = home.child('Wide picture')
    if wide is not None:
        figs = [figure(S, item, shape='21x9', colour='stage', cls='sn-fig--full', where='Home › Wide picture › ' + item.title) for item in wide.items()]
        figs = [f for f in figs if f]
        if figs:
            parts.append('<section class="sn-figs sn-figs--single" aria-label="Image">\n%s\n</section>' % '\n'.join(figs))

    # About
    about = home.child('About')
    has_about = False
    if about is not None:
        label = S.text(about.get('label'), 'Home › About › label')
        title = S.text(about.get('title'), 'Home › About › title')
        paras = S.paras(about, 'Home › About')
        if paras:
            has_about = True
            head = ''
            if label:
                head += '<p class="label sn-eyebrow">%s</p>\n' % inline(label)
            if title:
                head += '<h2 class="title">%s</h2>\n' % inline(title)
            parts.append('<section id="about" class="sn-band">\n<div class="sn-inner sn-about">\n<div class="sn-about-head">\n%s</div>\n'
                         '<div class="sn-about-body">\n%s\n</div>\n</div>\n</section>' % (head, body_paras(paras)))

    # Support
    support = home.child('Support')
    has_support = False
    if support is not None:
        label = S.text(support.get('label'), 'Home › Support › label')
        title = S.text(support.get('title'), 'Home › Support › title')
        paras = S.paras(support, 'Home › Support')
        if S.show_support:
            has_support = True
            box = []
            if label:
                box.append('<p class="label sn-upper sn-muted">%s</p>' % inline(label))
            if title:
                box.append('<h2 class="title">%s</h2>' % inline(title))
            if paras:
                box.append(body_paras(paras))
            box.append('<a class="sn-btn sn-btn-primary sn-btn-lg" href="%s">%s</a>' % (esc(S.support_link or '#support'), esc(S.support_label)))
            if S.sponsor:
                box.append('<p class="small sn-muted sn-measure">%s</p>' % inline(S.sponsor))
            parts.append('<section id="support" class="sn-support">\n<div class="sn-support-box">\n%s\n</div>\n</section>' % '\n'.join(box))
        elif not S.support_link:
            S.opens.append('Site › support link is still a blank, so the published site leaves out the Support section, its buttons and the sponsor line.')

    links = []
    if has_now:
        links.append((S.menu['now'], '#now', 'here'))
    links.append((S.menu['works'], 'works/', ''))
    links.append((S.menu['store'], 'store/', ''))
    if has_about:
        links.append((S.menu['about'], '#about', ''))
    mark = '<div class="sn-mark">\n<img src="{root}static/img/wordmark.svg" alt="%s" width="583" height="72">\n</div>\n\n' % esc(S.name)
    description = plain(intro[0][0]) if intro else ''
    return shell(S, path='', root='', title=S.name, description=description,
                 head=header(S, links, S.support_href(''), ''), before_main=mark,
                 main='\n\n'.join(p for p in parts if p), foot=footer(S, with_sponsor=not has_support))


def page_links(S, current, root):
    return [(S.menu['home'], root or './', ''),
            (S.menu['works'], root + 'works/', 'page' if current == 'works' else ''),
            (S.menu['store'], root + 'store/', 'page' if current == 'store' else '')]


def render_works(S):
    page = S.section('Works')
    title = S.text(page.get('title'), 'Works › title') or 'Works'
    intro = S.paras(page, 'Works')
    parts = ['<section class="sn-hero sn-hero--page">\n<h1 class="display">%s</h1>\n%s\n</section>' % (inline(title), body_paras(intro))]
    parts.append(figure_pair(S, page.child('Featured films'), 'Works › Featured films', 'Featured films'))

    page.child('List')   # the words around the list; they are read through S.word
    link_words = {kind: S.link_word(kind) for kind in LINK_WORDS}   # every link label is a valid line here, used today or not
    present = [name for _, name in KINDS if any(w['kind'] == name for w in S.works)]
    chip_words = {'Live': S.word('live', 'Live'), 'Film': S.word('film', 'Film'),
                  'Collaboration': S.word('collaborations', 'Collaborations'),
                  'Music': S.word('music', 'Music'), 'Writing': S.word('writing', 'Writing')}
    chips = ['<button type="button" class="sn-btn sn-chip-on" aria-pressed="true" data-pick="all">%s</button>' % esc(S.word('all', 'All'))]
    chips += ['<button type="button" class="sn-btn" aria-pressed="false" data-pick="%s">%s</button>' % (KIND_SLUG[k], esc(chip_words[k])) for k in present]
    count = S.word('count', 'Showing {shown} of {total}')
    end = S.word('end', 'All {total} shown. End of the list.')
    more = S.word('more', 'Show more works')
    total = len(S.works)

    def fill(template):
        return template.replace('{shown}', str(total)).replace('{total}', str(total))

    rows = []
    for w in S.works:
        link = ''
        if w.get('links'):
            first = w['links'][0]
            word = link_words.get(first['type']) or link_words['other']
            link = '<a class="sn-btn sn-btn-link sn-tap" href="%s" target="_blank" rel="noopener" aria-label="%s">%s</a>' % (
                esc(first['url']), esc('%s: %s' % (word, w['title'])), esc(word))
        rows.append('<li class="sn-row" data-kind="%s">\n<span class="meta sn-row-year">%s</span>\n<span class="body sn-row-title">%s</span>\n'
                    '<span class="small sn-row-text">%s</span>\n<span class="label sn-row-kind">%s</span>\n<span class="sn-row-link">%s</span>\n</li>'
                    % (KIND_SLUG[w['kind']], esc(w['year'] or S.no_year), esc(w['title']), inline(w.get('text', '')), esc(S.kind_label[w['kind']]), link))
    parts.append(
        '<section class="sn-list" aria-label="All works" data-works data-step="%d" data-count="%s" data-end="%s">\n'
        '<div class="sn-chips" role="group" aria-label="%s" data-chips hidden>\n%s\n</div>\n'
        '<p class="meta sn-count" aria-live="polite" data-count-line>%s</p>\n'
        '<ul class="sn-rows sn-rows--all">\n%s\n</ul>\n'
        '<div class="sn-list-more" data-more hidden>\n<button type="button" class="sn-btn">%s</button>\n</div>\n'
        '<p class="meta sn-list-end" data-end-line tabindex="-1">%s</p>\n'
        '</section>\n<script src="../static/works.js"></script>'
        % (STEP, esc(count), esc(end), esc(S.word('filter name', 'Filter by medium')), '\n'.join(chips),
           esc(fill(count)), '\n'.join(rows), esc(more), esc(fill(end))))
    return shell(S, path='works/', root='../', title='%s · %s' % (plain(inline(title)), S.name),
                 description=plain(intro[0][0]) if intro else '',
                 head=header(S, page_links(S, 'works', '../'), S.support_href('../'), '../'),
                 main='\n\n'.join(p for p in parts if p), foot=footer(S, with_sponsor=True))


def render_store(S):
    page = S.section('Store')
    title = S.text(page.get('title'), 'Store › title') or 'Store'
    intro = S.paras(page, 'Store')
    parts = ['<section class="sn-hero sn-hero--page">\n<h1 class="display">%s</h1>\n%s\n</section>' % (inline(title), body_paras(intro))]

    books = page.child('Books')
    colours = ['daylight', 'dusk', 'amber']
    articles = []
    for i, item in enumerate(books.items() if books is not None else []):
        where = 'Store › Books › ' + item.title
        name = S.text(item.title, where)
        w = None if blank(item.title) else S.work(item.title, where)
        note = S.text(item.get('note'), where + ' › note')
        line = S.text(item.get('line'), where + ' › line')
        extra = S.paras(item, where)
        details = S.text(item.get('details'), where + ' › details')
        button = S.text(item.get('button'), where + ' › button') or LINK_WORDS['amazon']
        href = S.url(item.get('link'), where + ' › link')
        if not href and w:
            buy = [l for l in w['links'] if l['type'] == 'amazon'] or w['links']
            href = buy[0]['url'] if buy else ''
        picture, picture_alt = item.get('cover'), item.get('alt')
        if not name:
            continue   # the heading itself is still a blank; its other blanks are listed above
        cover = S.image(picture, picture_alt, where + ' › cover')
        slot = ''
        if cover:
            slot = '<div class="sn-slot sn-slot--2x3 sn-slot--contain sn-book-cover"><img src="{root}%s" alt="%s"%s decoding="async"></div>\n' % (
                cover['src'], esc(cover['alt']), '' if i == 0 else ' loading="lazy"')
        else:
            S.opens.append('%s: no cover picture yet' % where)
            if S.draft or not S.hide_empty:
                slot = '<div class="sn-slot sn-slot--2x3 sn-slot--%s sn-book-cover meta">%s</div>\n' % (colours[i % 3], 'Cover' if S.draft else '')
        description = line or (w['desc'] or w['role'] if w else '')
        body = []
        if note:
            body.append('<p class="meta sn-muted">%s</p>' % inline(note))
        body.append('<h2 class="title">%s</h2>' % inline(name))
        if description:
            body.append('<p class="body sn-measure">%s</p>' % inline(description))
        if extra:
            body.append(body_paras(extra))
        if details:
            body.append('<p class="meta sn-muted">%s</p>' % inline(details))
        if href:
            body.append('<a class="sn-btn sn-book-buy" href="%s" target="_blank" rel="noopener" aria-label="%s">%s</a>' % (
                esc(href), esc('%s: %s' % (button, plain(inline(name)))), esc(button)))
        articles.append('<article class="sn-book">\n%s<div class="sn-book-body">\n%s\n</div>\n</article>' % (slot, '\n'.join(body)))
    if articles:
        parts.append('<section class="sn-books" aria-label="Books">\n\n%s\n\n</section>' % '\n\n'.join(articles))

    music = page.child('Music')
    if music is not None:
        label = S.text(music.get('label'), 'Store › Music › label')
        paras = S.paras(music, 'Store › Music')
        links = []
        for item in music.items():
            where = 'Store › Music › ' + item.title
            name = S.text(item.title, where)
            href = S.url(item.get('link'), where)
            if href and name:
                links.append('<a class="sn-btn sn-btn-link sn-tap" href="%s" target="_blank" rel="noopener">%s</a>' % (esc(href), esc(name)))
        if paras or links:
            block = []
            if label:
                block.append('<p class="label sn-upper sn-muted">%s</p>' % inline(label))
            if paras:
                block.append(body_paras(paras))
            if links:
                block.append('<div class="sn-music-links">\n%s\n</div>' % '\n'.join(links))
            parts.append('<section class="sn-music" aria-label="%s">\n%s\n</section>' % (esc(plain(inline(label)) or 'Music'), '\n'.join(block)))
    return shell(S, path='store/', root='../', title='%s · %s' % (plain(inline(title)), S.name),
                 description=plain(intro[0][0]) if intro else '',
                 head=header(S, page_links(S, 'store', '../'), S.support_href('../'), '../'),
                 main='\n\n'.join(p for p in parts if p), foot=footer(S, with_sponsor=True))


def render_404(S):
    node = S.section('Site').child('Not found') or Node()
    title = S.text(node.get('title'), 'Site › Not found › title') or 'Page not found'
    button = S.text(node.get('button'), 'Site › Not found › button')
    paras = S.paras(node, 'Site › Not found')
    block = ['<h1 class="display">%s</h1>' % inline(title)]
    if paras:
        block.append(body_paras(paras))
    if button:
        block.append('<div><a class="sn-btn" href="./">%s</a></div>' % esc(button))
    main = '<section class="sn-hero sn-hero--page sn-hero--end">\n%s\n</section>' % '\n'.join(block)
    return shell(S, path='404.html', root='', title='%s · %s' % (plain(inline(title)), S.name), description='',
                 head=header(S, page_links(S, '', ''), '', ''), main=main, foot=footer(S, with_sponsor=False), base=S.base_path)


def render_moved(S, target):
    """A page at an old Obsidian Publish address. It sends the visitor on."""
    there = '%s/%s' % (S.address, target.split('?')[0].split('#')[0].lstrip('./'))
    return ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<title>%s</title>\n'
            '<meta name="robots" content="noindex">\n<link rel="canonical" href="%s">\n'
            '<meta http-equiv="refresh" content="0; url=%s">\n<script>location.replace(%s)</script>\n</head>\n'
            '<body>\n<p><a href="%s">%s: this page has moved.</a></p>\n</body>\n</html>\n'
            % (esc(S.name), esc(there), esc(target), json.dumps(target), esc(target), esc(S.name)))


# ---------- writing it out ----------

def write(outdir, rel, content):
    path = os.path.join(outdir, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(content)


def as_spelled(folder, rel):
    """rel, a path inside folder, with each name as the disk spells it. None if a part is not there at all."""
    spelled = []
    for part in rel.split('/'):
        try:
            names = os.listdir(os.path.join(folder, *spelled))
        except OSError:
            return None
        if part not in names:
            close = [n for n in names if n.lower() == part.lower()]
            if not close:
                return None
            part = close[0]
        spelled.append(part)
    return '/'.join(spelled)


def within(path, folder):
    """True when path is folder or sits somewhere under it. Compared as the disk sees them,
    so Images/x counts as inside images/ on a disk that ignores case, and a path that does not exist yet still counts."""
    path, folder = os.path.realpath(path), os.path.realpath(folder)
    if path == folder or path.startswith(folder.rstrip(os.sep) + os.sep):
        return True
    while True:
        try:
            if os.path.samefile(path, folder):
                return True
        except OSError:
            pass   # this part of the path does not exist yet; try the folder above it
        parent = os.path.dirname(path)
        if parent == path:
            return False
        path = parent


def safe_out(out):
    """The folder to write, or a refusal. A build replaces the whole folder, so it must not be anything else."""
    out = os.path.realpath(out)
    if within(HERE, out):
        raise BuildError("--out names %s, which holds the site's own files. A build replaces the whole folder. Name an empty one, such as _site." % out)
    if within(out, STATIC) or within(out, IMAGES):
        raise BuildError("--out names %s, which is inside the site's static or images folder. Name an empty folder, such as _site." % out)
    if os.path.lexists(out):
        if not os.path.isdir(out):
            raise BuildError('--out names a file, not a folder: %s' % out)
        names = set(os.listdir(out)) - {'.DS_Store'}
        built_before = {'index.html', '404.html'} <= names
        not_ours = names & {'build.py', 'language.md', 'works.json', '.git'}
        if names and (not built_before or not_ours):
            raise BuildError('%s already holds files this script did not write, and a build would replace them. '
                             'Name an empty folder, or clear that one yourself first.' % out)
    return out


def build(out=OUT, draft=False, deployed_at='', save=True, language=None, works=None):
    """Build once. Returns {'pages', 'works', 'opens', 'warnings'}."""
    S = Site(draft=draft, deployed_at=deployed_at, language=language, works=works)
    pages = {
        'index.html': render_home(S),
        'works/index.html': render_works(S),
        'store/index.html': render_store(S),
        '404.html': render_404(S),
    }
    S.finish()
    if save:
        out = safe_out(out)
        # Write beside the old folder under a name nothing else has, then swap. A failed build leaves the old one alone.
        try:
            os.makedirs(os.path.dirname(out), exist_ok=True)
            tmp = tempfile.mkdtemp(prefix='.site-', dir=os.path.dirname(out))
        except OSError as e:
            raise BuildError('--out names %s, and a folder cannot be made there: %s' % (out, e.strerror or e))
        try:
            os.chmod(tmp, 0o755)
            for rel, content in pages.items():
                write(tmp, rel, content)
            shutil.copytree(STATIC, os.path.join(tmp, 'static'), ignore=shutil.ignore_patterns('.DS_Store'))
            for rel in sorted(S.images):
                dest = os.path.join(tmp, 'images', rel)
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                shutil.copyfile(os.path.join(IMAGES, rel), dest)
            for old, target in OLD_PAGES.items():
                moved = render_moved(S, target)
                for name in {old, old.replace(' ', '+')}:
                    write(tmp, name + '.html', moved)
            if not S.noindex:
                urls = ''.join('<url><loc>%s/%s</loc></url>\n' % (S.address, p) for p in ('', 'works/', 'store/'))
                write(tmp, 'sitemap.xml', '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n%s</urlset>\n' % urls)
                write(tmp, 'robots.txt', 'User-agent: *\nAllow: /\nSitemap: %s/sitemap.xml\n' % S.address)
            if os.path.isdir(out):
                shutil.rmtree(out)
            os.replace(tmp, out)
        except BaseException:
            shutil.rmtree(tmp, ignore_errors=True)
            raise

    def unique(items):
        seen, result = set(), []
        for i in items:
            if i not in seen:
                seen.add(i)
                result.append(i)
        return result
    return {'pages': len(pages), 'works': len(S.works), 'opens': unique(S.opens), 'warnings': unique(S.warnings), 'notes': unique(S.notes)}


def main(argv=None):
    ap = argparse.ArgumentParser(description='Build sleep-nod.com from language.md and works.json.')
    ap.add_argument('--draft', action='store_true', help='show blanks and empty pictures, as the live preview does')
    ap.add_argument('--check', action='store_true', help='write nothing; list open blanks and anything that looks wrong')
    ap.add_argument('--out', default=OUT, help='folder to write (default: _site)')
    ap.add_argument('--deployed-at', default=None, help='the address this build will be served at; set by the publishing workflow')
    ap.add_argument('--language', default=None, help='another language file (for tests)')
    ap.add_argument('--works', default=None, help='another works file (for tests)')
    args = ap.parse_args(argv)
    try:
        if args.deployed_at is not None and not args.deployed_at.strip():
            raise BuildError('--deployed-at was given with no address after it. The publishing workflow fills it in from GitHub Pages. '
                             'If this came from there, check that Pages is on for the repo.')
        report = build(out=os.path.abspath(args.out), draft=args.draft, deployed_at=(args.deployed_at or '').strip(), save=not args.check,
                       language=args.language, works=args.works)
    except BuildError as e:
        print('Could not build: %s' % e, file=sys.stderr)
        return 1
    for note in report['notes']:
        print(note)
    if args.check:
        print('%d works, %d pages.' % (report['works'], report['pages']))
        print('\nStill open (%d). The published site leaves these out:' % len(report['opens']))
        for o in report['opens']:
            print('  - ' + o)
        print('\nLooks wrong (%d):' % len(report['warnings']))
        for w in report['warnings']:
            print('  - ' + w)
        return 0
    where = os.path.abspath(args.out)
    where = os.path.relpath(where, HERE) if where.startswith(HERE + os.sep) else where
    print('Built %d pages with %d works into %s%s.' % (report['pages'], report['works'], where, ' (draft view)' if args.draft else ''))
    if report['warnings']:
        print('Looks wrong (%d):' % len(report['warnings']))
        for w in report['warnings']:
            print('  - ' + w)
    if report['opens']:
        print('%d blanks still open. See them with: python3 build.py --check' % len(report['opens']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
