import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import bot,update_boxscan as up

class Tests(unittest.TestCase):
    def test_set(self):
        with tempfile.TemporaryDirectory() as t,patch.object(bot,'tell') as tell:
            base=Path(t)
            (base/'draft').mkdir()
            path=base/'draft/record.json'
            bot.write(path,{'product_name':'Example'})
            def send(text):
                tell.reset_mock()
                bot.handle({'chat':{'id':1},'text':text},base)
                tell.assert_called_once()
                return tell.call_args.args[1]
            self.assertEqual(send('/set color White'),'Color updated to White')
            self.assertEqual(send('/set sku -'),'SKU cleared.')
            self.assertEqual(send('/set contents '+'a'*120),'Contents updated.')
            self.assertIn('Color: White',send('/show'))
            self.assertEqual(bot.read(path)['contents'],['a'*120])
    def test_update(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            data={n:b'# setup' for n in up.FILES}
            def fetch(url):
                if '/git/trees/' in url:
                    return json.dumps({'tree':[dict(path=n,sha=up.blob(d),type='blob',mode='100644') for n,d in data.items()]}).encode()
                return data[url.split('/')[-1]]
            for n,d in data.items():(root/n).write_bytes(d)
            up.update(root,fetch)
            (root/'README.md').write_bytes(b'custom notes')
            data['bot.py']=b'# next'
            up.update(root,fetch)
            self.assertEqual((root/'bot.py').read_bytes(),b'# next')
            self.assertEqual((root/'README.md').read_bytes(),b'custom notes')
            (root/'bot.py').write_bytes(b'# custom')
            up.update(root,fetch)
            self.assertEqual((root/'bot.py').read_bytes(),b'# custom')

class SignIn(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path=Path(folder.name)/'.private'/'telegram.dpapi'
        self.start(patch.object(bot,'SECRET',self.path))
        self.start(patch.object(bot,'TOKEN',''))
        self.key='123:fake-test-only'
        self.clip=self.start(patch.object(bot,'clipboard_token',return_value=self.key))
        self.input=self.start(patch('builtins.input',return_value=''))
        self.api=self.start(patch.object(bot,'api',side_effect=lambda method:{'id':123} if method=='getMe' else {}))
    def start(self,p):
        self.addCleanup(p.stop)
        return p.start()
    @patch.object(bot,'protect',side_effect=lambda data,*args:data[::-1])
    def test_restart(self,crypto):
        self.assertEqual(bot.login()['id'],123)
        self.assertEqual(self.path.read_bytes(),self.key.encode()[::-1])
        bot.TOKEN=''
        self.assertEqual(bot.login()['id'],123)
        self.assertEqual(bot.TOKEN,self.key)
        self.input.assert_called_once()
        self.clip.assert_called_once()
    def test_once(self):
        self.input.return_value='ONCE'
        self.assertEqual(bot.login()['id'],123)
        self.assertFalse(self.path.exists())
    def test_network_error(self):
        self.api.side_effect=OSError
        self.assertIsNone(bot.login())
        self.assertFalse(self.path.exists())
    @patch.object(bot,'protect',side_effect=OSError)
    def test_protection_failure(self,crypto):
        self.path.parent.mkdir()
        self.path.write_bytes(b'old')
        self.assertEqual(bot.login(reset=True)['id'],123)
        self.assertEqual(self.path.read_bytes(),b'old')
    @unittest.skipUnless(bot.os.name=='nt','Requires Windows DPAPI')
    def test_windows(self):
        bot.remember(self.key)
        self.assertNotIn(self.key.encode(),self.path.read_bytes())
        self.assertEqual(bot.protect(self.path.read_bytes(),True),self.key.encode())
    def test_migrate_launchers(self):
        root=self.path.parent.parent
        for name in up.LEGACY:
            (root/name).write_bytes((up.ROOT/name).read_bytes())
        custom=root/'Telegram.cmd'
        custom.write_bytes(b'custom')
        up.retire(root)
        self.assertEqual(list(root.glob('*.cmd')),[custom])
        self.assertEqual(custom.read_bytes(),b'custom')
