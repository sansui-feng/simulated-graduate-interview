"""Pack E's compiled, fully local demo. No database, index, recordings or settings."""
import pathlib,sys,re
base=pathlib.Path(__file__).resolve().parent; index=(base.parent/'index.html').read_text()
js=(base/'practice.js').read_text();css=(base/'practice.css').read_text()
# Keep E's page shell and embed only its published bundle (source maps not included).
head=index.split('  <script>')[0]
assert '<div id="app"></div>' in head and index.count('  <script>')==1
css=re.sub(r'</style',r'<\\/style',css,flags=re.I);js=re.sub(r'</script',r'<\\/script',js,flags=re.I)
out=pathlib.Path(sys.argv[1]);out.write_text(head.replace('<html lang=', '<html data-local-demo lang=').replace('</head>','<style>'+css+'</style></head>')+'<script>'+js+'</script></body></html>\n')
print(out.name,out.stat().st_size,'bytes')
