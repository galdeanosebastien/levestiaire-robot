# Affiche le texte d'une feuille de match FFHB (PDF), pour étudier sa structure.
import sys, io, urllib.request
from pypdf import PdfReader
url = sys.argv[1]
data = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30).read()
r = PdfReader(io.BytesIO(data))
if r.is_encrypted: r.decrypt('')
for i, p in enumerate(r.pages):
    print(f'===== page {i+1}')
    print(p.extract_text())
