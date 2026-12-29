"""Local-only translation data, exact public text and protected token tests."""
import sys,json,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from build_locales import protect,restore,native_piece,localize_native,load_catalogs,corpus,TextCorpus,LANGS,refine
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
if __name__=='__main__':unittest.main()
