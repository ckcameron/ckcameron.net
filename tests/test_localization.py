"""Local-only translation data, exact public text and protected token tests."""
import sys,json,unittest,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from build_locales import protect,restore,native_piece,localize_native,load_catalogs,corpus,TextCorpus,LANGS,refine,wrap_native,native_cells,LABELS
class LocaleTests(unittest.TestCase):
    def test_preserved_technical_tokens_and_reject_corruption(self):
        original='CK Cameron uses AWS, Python, 48 rows, https://www.ckcameron.net/, and git status.'
        protected,parts=protect(original)
        self.assertIn('CK Cameron',parts);self.assertIn('AWS',parts);self.assertIn('48',parts)
        self.assertTrue(any(x.rstrip(',')=='https://www.ckcameron.net/' for x in parts));self.assertIn('git status',parts)
        self.assertEqual(restore(protected,parts),original)
        self.assertIsNone(restore(protected.replace('ZXQ0000QXZ',''),parts))
        self.assertIsNone(restore(protected+'\x1b',parts))
    def test_refinement_rejects_identity_suffixes_and_changed_figures(self):
        x=refine({'CK Cameron':'CK Cameronの特長','GitHub ↗':'GitHub unknown',
                  'chase@ckcameron.net':'chase@ckcameron.net translation',
                  '18 engineers':'18 engineers and 19 more',
                  'Built 20 million signatures.':'Construido 20 firmas.',
                  'Nov 2022 – Jun 2024':'2022–2024'},'ja')
        for key in ('CK Cameron','GitHub ↗','chase@ckcameron.net','18 engineers','Built 20 million signatures.','Nov 2022 – Jun 2024'):
            self.assertNotIn(key,x)
        self.assertEqual(x['18 years'],'18年')
    def test_native_directory_names_and_contact_are_literal(self):
        text='Development\n===========\nSubdirectories:\n  Career — Professional experience\nLanguages, DSLs and formats I write in: Lua, Rust.\nPublic site: https://www.ckcameron.net/software.html\n'
        catalog={'Subdirectories:':'Unterverzeichnisse:','Professional experience':'Berufserfahrung','Languages, DSLs and formats I write in':'Programmiersprachen'}
        out=localize_native(text,catalog)
        self.assertIn('Development\n===========',out);self.assertIn('  Career — Berufserfahrung',out)
        self.assertIn('Programmiersprachen: Lua, Rust.',out)
        self.assertIn('Public site: https://www.ckcameron.net/software.html',out)
        self.assertIsNone(native_piece('chase@ckcameron.net | +1(213)875-1186'))
    def test_native_word_wrap_preserves_identifiers_and_generated_text(self):
        raw='  '+('word '*30)+'https://www.ckcameron.net/assets/ck-cameron-public.asc'
        wrapped=wrap_native(raw)
        self.assertTrue(all(native_cells(line)<=160 for line in wrapped.splitlines()))
        self.assertIn('https://www.ckcameron.net/assets/ck-cameron-public.asc',wrapped)
        self.assertTrue(all(line.startswith('  ') for line in wrapped.splitlines()))
        self.assertEqual(re.sub(r'\s+','',raw),re.sub(r'\s+','',wrapped))
        with self.assertRaises(ValueError):wrap_native('a'*161)
        self.assertEqual(wrap_native('  Discord: ckcameron        GitHub: https://github.com/ckcameron\n'),'  Discord: ckcameron        GitHub: https://github.com/ckcameron\n')
        data=json.loads((ROOT/'scripts/zsh/site-content.json').read_text())
        for lang,catalog in [('',{}),*load_catalogs().items()]:
            for name,value in [('startup',data['startup']),*[(k,r['readme']) for k,r in data['directories'].items()]]:
                with self.subTest(lang=lang,name=name):
                    translated=localize_native(value,catalog,heading=name!='startup')
                    output=wrap_native(translated)
                    self.assertTrue(all(native_cells(line)<=160 for line in output.splitlines()))
                    self.assertEqual(re.sub(r'\s+','',translated),re.sub(r'\s+','',output))
                    self.assertEqual(re.findall(r'https://[^\s]+',translated),re.findall(r'https://[^\s]+',output))
    def test_browser_corpus_excludes_code_and_visitor_inputs(self):
        p=TextCorpus();p.feed('<div aria-label="Label">Public prose<pre>pwd</pre><code>private code</code><script>evil()</script></div>')
        self.assertEqual(p.values,{'Label','Public prose'})
        self.assertIn('Development',corpus());self.assertIn('Automatic translation:',corpus())
        catalogs=load_catalogs()
        self.assertEqual(tuple(catalogs),LANGS)
        for lang,term in [('de','Entwicklung'),('ja','開発'),('es','Desarrollo')]:
            c=catalogs[lang];self.assertEqual(c['Development'],term);self.assertGreater(len(c),0.7*len(corpus()));self.assertIn("Leadership and Accomplishments",c);self.assertIn("Organizations I have worked for or with",c)
            self.assertFalse(any('\x1b' in v or v.startswith('PORTFOLIO_') for v in c.values()))
            self.assertTrue(all(isinstance(x,str) for x in c.values()))
    def test_guest_boot_stage_labels_have_local_translations(self):
        keys=[k for k in LABELS if k.startswith('Loading Zsh guest… ')]
        self.assertEqual(len(keys),6)
        script=(ROOT/'site/assets/terminal.js').read_text()
        for i,(lang,catalog) in enumerate(load_catalogs().items()):
            for key in keys:
                with self.subTest(lang=lang,key=key):
                    self.assertIn(key,script)
                    self.assertEqual(catalog[key],LABELS[key][i])
if __name__=='__main__':unittest.main()
