"""Talk Builder answers for Watchtower Conductor.
Usage:
  python3 -I tools/talkbuilder.py apply <notes.json or weeks/<start>.json> <talkbuilder_reply.txt> <YYYY-MM-DD>
The reply file is the ChatGPT page text from the Talk Builder answer (from "Worked for" / "ChatGPT said:" to the end).
Replaces listen (answers), bk (aux questions), pt, review, intro and close; keeps everything else.
Exits with an error (and changes nothing) if the groups don't match the article's question groups.
"""

import re, json, sys
def norm(s): return re.sub(r'[^a-z0-9]', '', s.lower())
def subheads(path, doc):
    # the article's own subheadings: Talk Builder repeats them between groups, and they must not end up in an answer
    raw = doc.get('raw')
    if not raw and path.endswith('-notes.json'):
        try: raw = json.load(open(path[:-len('-notes.json')] + '.json')).get('raw')
        except OSError: raw = None
    if not raw: print('WARNING: article text not found, so subheadings could not be removed from the answers')
    return {norm(l) for l in (raw or '').split('\n') if re.search('[A-Z]{3}', l) and l == l.upper()}
def parse(text, heads=()):
    text = text.replace('­','').replace('righteoushearted','righteous-hearted')
    lines = [l.strip() for l in text.split('\n')]
    lines = [l for l in lines if l and norm(l.lstrip('#- ')) not in heads or re.match(r'^\d+(-\d+)?$', l)]
    # cut off chrome
    try: start = next(i for i,l in enumerate(lines) if re.match(r'^\d+(-\d+)?$', l))
    except StopIteration: raise SystemExit('no groups found')
    groups, review, opening, closing = {}, [], [], []
    cur = None; mode = None; part = None; partq = {}
    stop_re = re.compile(r'^(ChatGPT can make mistakes|Latest response|Preparation note:)')
    for l in lines[start:]:
        if stop_re.match(l): mode = 'end'
        if mode == 'end': continue
        m = re.match(r'^(\d+)(?:-(\d+))?$', l)
        if m and mode not in ('open','close'):
            cur = {'from': int(m.group(1)), 'to': int(m.group(2) or m.group(1)), 'q': '', 'listen': [], 'bk': [], 'pt': []}
            groups[cur['from']] = cur; mode = 'q'; part = None; continue
        rm = re.match(r'^Review (\d+)$', l)
        if rm: cur = {'q':'', 'a': []}; review.append(cur); mode = 'rq'; continue
        if re.match(r'^Suggested opening (remarks|comments)', l, re.I): mode = 'open'; continue
        if re.match(r'^Suggested (concluding|closing) (remarks|comments)', l, re.I): mode = 'close'; continue
        if mode == 'open': opening.append(l); continue
        if mode == 'close': closing.append(l); continue
        if l == 'REVIEW QUESTIONS' or (l.isupper() and len(l) > 3 and not l.startswith('(')): continue
        if mode == 'rq': cur['q'] = l; mode = 'ra'; continue
        if mode == 'ra': cur['a'].append(l.lstrip('- ').strip()); continue
        if cur is None: continue
        pm = re.match(r'^\(([a-c])\)\s+(.+\?)$', l)
        if pm and mode in ('q','a'):
            part = pm.group(1); cur['q'] += (' ' if cur['q'] else '') + l; mode = 'a'; cur.setdefault('parts', []).append(part); continue
        if mode == 'q':
            mode = 'a'
            if l.endswith('?'): cur['q'] = l; continue
        am = re.match(r'^(?:Additional )?[Aa]uxiliary question:\s*(.+)$', l)
        if am: cur['bk'].append({'q': am.group(1), 'a': []}); mode = 'aux'; continue
        if re.match(r'^Additional thought:?$', l): mode = 'pt'; continue
        if re.match(r'^Picture comment:?$', l): mode = 'pic'; continue
        if mode == 'pic': cur['listen'].append({'t': 'Picture: ' + l.lstrip('- ').strip(), 'part': part, 'box': False}); continue
        if mode == 'aux': cur['bk'][-1]['a'].append(l.lstrip('- ').strip()); continue
        if mode == 'pt': cur['pt'].append(l.lstrip('- ').strip()); continue
        if l.startswith('Box'): cur['box'] = True; cur['listen'].append({'t': l, 'part': part, 'box': True, 'head': True}); continue
        cur['listen'].append({'t': l.lstrip('- ').strip(), 'part': part, 'box': cur.get('box', False)})
    return groups, review, opening, closing

def to_notes(groups, review):
    out = {}
    for k, g in groups.items():
        listen, seen = [], set()
        for it in g['listen']:
            if it.get('head'): continue
            t = it['t']
            if it['box'] and 'box' not in seen: t = 'Box: ' + t; seen.add('box')
            p = it['part']
            if p and p not in seen:
                t = f'({p}) ' + t; seen.add(p)
            if p and p != 'a' and g['to'] > g['from']:
                idx = 'abc'.index(p); pn = min(g['from'] + idx, g['to'])
                t = f'Paragraph {pn}: ' + t
            listen.append(t)
        out[str(k)] = {'listen': listen, 'bk': [{'q': b['q'], 'a': ' '.join(b['a'])} for b in g['bk']], 'pt': g['pt']}
    return out


def main():
    import sys
    if len(sys.argv) != 5 or sys.argv[1] != 'apply': raise SystemExit(__doc__)
    path, reply, date = sys.argv[2], sys.argv[3], sys.argv[4]
    doc = json.load(open(path)); n = doc['notes'] if 'notes' in doc else doc
    groups, review, opening, closing = parse(open(reply).read(), subheads(path, doc))
    tb = to_notes(groups, review)
    miss = [k for k in n['g'] if k not in tb]; extra = [k for k in tb if k not in n['g']]
    if miss or extra: raise SystemExit(f'group mismatch, nothing changed: missing {miss} extra {extra}')
    for k, t in tb.items():
        if not t['listen']: raise SystemExit('no answers for group ' + k + ', nothing changed')
    for k, t in tb.items():
        g = n['g'][k]; g['listen'] = t['listen']
        if t['bk']: g['bk'] = t['bk']
        else: g.pop('bk', None)
        if t['pt']: g['pt'] = t['pt']
        else: g.pop('pt', None)
    old_rev = n.get('review') or []
    if review:
        rev = []
        for i, r in enumerate(review):
            m = re.search(r'\((Pars?\.[^)]*)\)\s*$', old_rev[i]) if i < len(old_rev) else None
            rev.append(' '.join(r['a']) + (f' ({m.group(1)})' if m else ''))
        n['review'] = rev
    if opening: n['intro'] = opening
    if closing: n['close'] = closing
    n['style'] = {'by': 'talkbuilder', 'date': date}
    json.dump(doc, open(path, 'w'), ensure_ascii=False, indent=1)
    print('Talk Builder applied:', len(tb), 'groups,', len(review), 'review answers, opening', bool(opening), 'closing', bool(closing))

if __name__ == '__main__':
    main()
