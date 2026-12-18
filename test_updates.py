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
            data['bot.py']=b'# next'
            up.update(root,fetch)
            self.assertEqual((root/'bot.py').read_bytes(),b'# next')
            (root/'bot.py').write_bytes(b'# custom')
            up.update(root,fetch)
            self.assertEqual((root/'bot.py').read_bytes(),b'# custom')
