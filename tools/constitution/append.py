"""Build constitution/notes.json from the National Archives transcriptions.

    python tools/constitution/append.py [--check]

Fetches https://www.archives.gov/founding-docs/constitution-transcript, .../amendments-11-27 and
.../bill-of-rights-transcript (stdlib urllib), and writes constitution/notes.json:
  status: each passage of the Articles that the Constitution transcription links to a later amendment
          (quoted passage, the amendment, and the National Archives note naming the change), plus the
          repeal of Amendment XVIII by section 1 of Amendment XXI;
  notes:  the National Archives transcription notes ("Note: ..." and "*Superseded/Changed by ...").
With --check, every quoted passage is confirmed present in the repository's constitution/*.md files
(whitespace-normalised) and the result is printed as N/N match. Commit with Kind: documentation.
"""
import html, json, re, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = 'https://www.archives.gov/founding-docs/'
ROMAN = {'xi': 11, 'xii': 12, 'xiii': 13, 'xiv': 14, 'xvi': 16, 'xvii': 17, 'xx': 20, 'xxv': 25}
DATES = {11: '1795-02-07', 12: '1804-06-15', 13: '1865-12-06', 14: '1868-07-09', 16: '1913-02-03',
         17: '1913-04-08', 20: '1933-01-23', 21: '1933-12-05', 25: '1967-02-10'}
# where each linked passage sits (the transcription links the passage only; located by text below)
WORDS = {'modified': 'modified', 'superseded': 'superseded', 'affected': 'modified'}


def get(page):
    req = urllib.request.Request(BASE + page, headers={'User-Agent': 'Mozilla/5.0'})
    return urllib.request.urlopen(req, timeout=60).read().decode('utf-8')


def text(s):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', s))).strip()


def norm(s):
    return re.sub(r'\s+', ' ', s).strip()


def locate(passage):
    for f in sorted((ROOT / 'constitution').glob('article-*.md')):
        sec = None
        for line in f.read_text(encoding='utf-8').splitlines():
            if line.startswith('## '):
                sec = line[3:].strip()
            elif norm(passage) in norm(line):
                return f.stem.replace('article-', 'Article '), sec
    return None, None


def main():
    tr, am, bor = get('constitution-transcript'), get('amendments-11-27'), get('bill-of-rights-transcript')
    body = tr[tr.find('We the People'):]
    notes = []
    for src, page in ((tr, 'constitution-transcript'), (am, 'amendments-11-27'), (bor, 'bill-of-rights-transcript')):
        b = re.sub(r'(?is)<(script|style|head)\b.*?</\1>', '', src)
        b = re.sub(r'(?i)<(br|/p|/div|/h[1-6]|/li|/td)\b[^>]*>', '\n', b)
        lines = [norm(html.unescape(re.sub(r'<[^>]+>', '', x))) for x in b.split('\n')]
        heading = None
        for line in lines:
            h = re.fullmatch(r'AMENDMENT ([XVI]+)', line)
            if h:
                heading = h.group(1)
            if line.startswith('Note:') or re.match(r'\*(Superseded|Changed) by', line):
                prov = ('Amendment ' + heading) if (page == 'amendments-11-27' and heading) else 'transcription'
                n = {'provision': prov, 'note': line, 'source': BASE + page}
                if n not in notes:
                    notes.append(n)
    status, ok, tot = [], 0, 0
    for m in re.finditer(r'<a[^>]*href="/founding-docs/amendments-11-27#toc-amendment-([xvi]+)"[^>]*>(.*?)</a>', body, re.S):
        num = ROMAN[m.group(1)]
        passage = text(m.group(2))
        art, sec = locate(passage)
        tot += 1
        ok += art is not None
        roman = m.group(1).upper()
        an = next((n['note'] for n in notes if n['provision'] == 'Amendment ' + roman and 'Article' in n['note']), '')
        kind = next((w for k, w in WORDS.items() if k in an), 'modified')
        status.append({'provision': f'{art}, {sec}' if art else 'Articles', 'passage': passage,
                       'state': kind, 'by': f'Amendment {roman}', 'date': DATES[num],
                       'note': an, 'source': BASE + 'constitution-transcript'})
    status.append({'provision': 'Amendment XVIII', 'passage': 'The eighteenth article of amendment to the '
                   'Constitution of the United States is hereby repealed.', 'state': 'repealed',
                   'by': 'Amendment XXI, section 1', 'date': DATES[21], 'note': '',
                   'source': BASE + 'amendments-11-27'})
    tot += 1
    ok += norm(status[-1]['passage']) in norm((ROOT / 'constitution/amendment-21.md').read_text(encoding='utf-8'))
    out = {'status': status, 'notes': notes}
    (ROOT / 'constitution/notes.json').write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n',
                                                 encoding='utf-8', newline='\n')
    print(f'{len(status)} status, {len(notes)} notes; passages {ok}/{tot} match')


if __name__ == '__main__':
    main()
