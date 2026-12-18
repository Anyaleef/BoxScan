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
        ident='20261218_000000_abcdef'
        files={ident:dict(id=ident,name=ident+' - old',mimeType=cloud.FOLDER)}
        rows=[cloud.LEGACY.copy(),[ident,'Old title']+['']*16,['remote-only','Keep']+['']*16]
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
                if 'json' in k:
                    item.update(k['json'])
                    return item
                item['md5Checksum']=md5(k['data'],usedforsecurity=False).hexdigest()
                return item
            if method=='GET':
                if url.endswith('A1:R1'):return {'values':rows[:1]}
                if url.endswith(('A:A','R:R')):
                    return {'values':[[row[0 if url.endswith('A:A') else -1]] for row in rows]}
                return {'sheets':[{'properties':{'sheetId':7,'title':'Sheet1','gridProperties':{'rowCount':1000}}}]}
            for req in k['json']['requests']:
                if 'moveDimension' in req:
                    move=req['moveDimension']
                    for r in rows:r.insert(move['destinationIndex'],r.pop(move['source']['startIndex']))
                if 'updateCells' in req:
                    update=req['updateCells']
                    n=update['start']['rowIndex']
                    vals=update['rows'][0]['values']
                    if n:
                        self.assertIn('link',vals[2]['userEnteredFormat']['textFormat'])
                    if n==len(rows):rows.append([])
                    rows[n]=[x['userEnteredValue']['stringValue'] for x in vals]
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
            self.assertEqual(len(rows),3)
            self.assertEqual(rows[0],cloud.HEADERS)
            self.assertEqual(rows[2][0],'Keep')
            self.assertEqual(rows[2][-1],'remote-only')
            self.assertEqual(files[ident]['name'],'=test - '+ident)
            self.assertEqual(rows[1][0],'=test')
            self.assertEqual(rows[1][3],'001234')
            self.assertEqual(len(files),5)
if __name__=='__main__':unittest.main()
