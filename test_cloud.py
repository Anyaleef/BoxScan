import json, tempfile, unittest
from unittest.mock import Mock, patch
from pathlib import Path
from hashlib import md5
import cloud

class Test(unittest.TestCase):
    def test_account_guard(self):
        s=Mock()
        s.get.return_value.json.return_value={'user':{'emailAddress':'wrong@example.org'}}
        with self.assertRaises(ValueError):cloud.verify(s,'expected@example.org')
        s.request.assert_not_called()
    def test_retry(self):
        files,rows={},[]
        def fake(session,method,url,**k):
            if url.endswith('/files'):
                if method=='GET':
                    q=k['params']['q']
                    return {'files':[v for key,v in files.items() if "value='"+key+"'" in q]}
                meta=k['json']
                key=meta['appProperties']['boxscan']
                self.assertNotIn(key,files)
                files[key]={'id':key,'mimeType':meta['mimeType']}
                return files[key]
            if method=='PATCH':
                item=files[url.split('/')[-1]]
                item['md5Checksum']=md5(k['data'],usedforsecurity=False).hexdigest()
                return item
            if method=='GET':
                return {'values':[row[:1] for row in rows] if url.endswith('A:A') else rows[:1]}
            self.assertEqual(k['params']['valueInputOption'],'RAW')
            row=k['json']['values'][0]
            if url.endswith('A2:R2'):rows[1]=row
            else: rows.append(row)
            return {}
        with tempfile.TemporaryDirectory() as t:
            base=Path(t)/'12345'
            ident='20261218_000000_abcdef'
            item=base/ident
            item.mkdir(parents=True)
            (item/'photo_01.jpg').write_bytes(b'fake')
            (item/'record.json').write_text(json.dumps(dict(status='approved',id=ident,images=['photo_01.jpg'],product_name='=test',sku='001234')))
            (base/'draft').mkdir()
            (base/'draft/record.json').write_text('invalid')
            with patch.object(cloud,'STATE',item),patch.object(cloud,'connect'),patch.object(cloud,'call',fake):
                cloud.sync(base,ident)
                cloud.sync(base)
            self.assertEqual(len(rows),2)
            self.assertEqual(rows[1][1],'=test')
            self.assertEqual(rows[1][6],'001234')
            self.assertEqual(len(files),5)
if __name__=='__main__':unittest.main()
