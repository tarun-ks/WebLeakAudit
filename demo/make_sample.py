"""Write demo/sample.jsonl: 60 invented pages on 20 invented hosts, for trying webleakaudit.
Every page has navigation, a sidebar, a footer and four main paragraphs. The paragraphs carry the annotation attribute cc-select and the class mark-selected.
Hosts 0 to 4 also wrap the main text in an <article> element (an ordinary content container that is NOT an annotation artifact).
The field `reference` holds the main text. All words are made up. Run: python -I -B demo/make_sample.py demo/sample.jsonl"""
import json
import random
import sys

SYL = ['ba', 'ko', 'ri', 'tu', 'me', 'sa', 'lo', 'ne', 'vi', 'da', 'po', 'ze', 'fa', 'gi', 'mu', 'ha']


def main(path):
    rng = random.Random(7)
    vocab = {k: [''.join(rng.choice(SYL) for _ in range(rng.randint(2, 3))) + str(rng.randint(0, 9)) for _ in range(300)] for k in ('main', 'nav', 'side', 'foot')}
    words = lambda k, n: ' '.join(rng.choice(vocab[k]) for _ in range(n))
    with open(path, 'w', encoding='utf-8') as f:
        for i in range(60):
            h = i % 20
            paras = [words('main', 28) for _ in range(4)]
            body = ''.join('<p class="mark-selected" cc-select="true">%s</p>' % p for p in paras)
            main_html = '<div>%s</div>' % body
            if h < 5:
                main_html = '<article>%s</article>' % main_html
            page = ('<html><head><title>Page %d</title><script>var tracker = 1;</script></head><body>'
                    '<div><p>%s</p></div>%s<div><p>%s</p></div><div><p>%s</p></div></body></html>'
                    % (i, words('nav', 30), main_html, words('side', 30), words('foot', 16)))
            f.write(json.dumps(dict(id='sample-%d' % i, url='%s://host%d.example.invalid/page%d' % ('https', h, i), html=page, reference=' '.join(paras))) + '\n')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'demo/sample.jsonl')
