"""Generate demo/demo.jsonl: six invented pages that imitate the annotation markers of WebMainBench HTML. No real web content.
Run: python -I -B demo/make_demo.py   (writes demo/demo.jsonl next to this file)"""
import json, os
STYLE = '<style id="cc-extraStyle" name="cc">.mark-selected { outline: 2px solid red; }</style>'
def page(i, title, paras, nav, quote='"'):
    q = quote; uid = lambda k: ' data-anno-uid=%sanno-uid-%d-%d%s' % (q, i, k, q)
    body = ['<nav%s class=%slinks%s>%s</nav>' % (uid(1), q, q, nav),
            '<h1%s cc-select=%strue%s class=%stitle mark-selected%s>%s</h1>' % (uid(2), q, q, q, q, title)]
    for k, p in enumerate(paras):
        a, b = p.split('|')
        # paragraph 0: the <p> itself is annotated. Later paragraphs: only the wrapper tags inside carry the markers (wrapper-bound markers).
        sel = ' cc-select=%strue%s class=%smark-selected%s' % (q, q, q, q) if k == 0 else ''
        body.append('<p%s%s><marked-text%s class=%smark-selected%s>%s </marked-text><br%s><marked-tail%s class=%smark-selected%s>%s</marked-tail></p>' % (uid(10 + k), sel, uid(30 + k), q, q, a, uid(50 + k), uid(70 + k), q, q, b))
    body.append('<footer%s>Imaginary Corp</footer>' % uid(99))
    return '<html><head><title>%s</title>%s</head><body%s>%s</body></html>' % (title, STYLE, uid(0), ''.join(body))
T = [('Garden notes', ['Tomatoes need sun|and water daily.', 'Basil grows fast|in warm weather.'], 'Home About'),
     ('Bridge repair log', ['The span was inspected|in March.', 'Cracks were sealed|before winter.'], 'Index Search'),
     ('Soup recipe', ['Chop the onions|and fry gently.', 'Add stock|then simmer for an hour.'], 'Menu Contact'),
     ('Chess opening', ['The king pawn advances|two squares.', 'Black replies|with the same move.'], 'Learn Play'),
     ('River levels', ['Levels rose|after the storm.', 'The gauge reads|three metres.'], 'Data Maps'),
     ('Library hours', ['The library opens|at nine each day.', 'It closes|at five on weekends.'], 'Visit Help')]
refs = ['Tomatoes need sun and water daily. Basil grows fast in warm weather.', 'The span was inspected in March. Cracks were sealed before winter.', 'Chop the onions and fry gently. Add stock then simmer for an hour.',
        'The king pawn advances two squares. Black replies with the same move.', 'Levels rose after the storm. The gauge reads three metres.', 'The library opens at nine each day. It closes at five on weekends.']
here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, 'demo.jsonl'), 'w', encoding='utf-8') as f:
    for i, ((t, ps, nav), ref) in enumerate(zip(T, refs)):
        f.write(json.dumps({'track_id': 'demo-%d' % i, 'url': 'https://example.invalid/%d' % i, 'html': page(i, t, ps, nav, quote='"' if i % 2 == 0 else "'"), 'groundtruth_content': t + '\n\n' + ref}, ensure_ascii=False) + '\n')
print('wrote', os.path.join(here, 'demo.jsonl'))
