import io, sys, urllib.request, pdfplumber
data = urllib.request.urlopen(urllib.request.Request(sys.argv[1], headers={'User-Agent': 'Mozilla/5.0'}), timeout=40).read()
with pdfplumber.open(io.BytesIO(data), password='') as pdf:
    p = pdf.pages[0]
    ws = p.extract_words(x_tolerance=1.5)
    print('NB MOTS', len(ws))
    for w in ws:
        if 225 < w['top'] < 300 or 420 < w['top'] < 590: print(round(w['x0']), round(w['x1']), round(w['top'],1), w['text'])
    t2 = pdf.pages[1].extract_text() or ''
    print('PAGE2', repr(t2[:600]))
