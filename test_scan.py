"""Synthetic fixtures only. No live Telegram, cloud or vision requests."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import bot, cloud, scan
from reconcile import resolve


class ScanTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(bot.STOP.clear)
        self.root=Path(temp.name)
        self.record=self.root/'draft'/'record.json'
        self.record.parent.mkdir()

    def test_progress(self):
        photo=self.root/'photo.png'
        Image.new('RGB',(12,12)).save(photo)
        with patch.object(scan.localocr,'read',return_value=[('DHL TRACKING',.1)]), \
             patch.object(scan,'read_codes',return_value=[('Code 128','shipment')]), \
             patch.object(scan,'extract') as vision, \
             patch.object(bot,'tell',return_value={'message_id':7}) as send, \
             patch.object(bot,'api',side_effect=[TimeoutError(),True]) as edit:
            self.assertTrue(bot.run_scan(1,[photo,self.root/'missing.png'],self.record))
            send.assert_called_once()
            self.assertIn('0/2',send.call_args.args[1])
            self.assertEqual(edit.call_count,2)
            for i,call in enumerate(edit.call_args_list,1):
                self.assertEqual(call.args,('editMessageText',))
                self.assertEqual(call.kwargs['message_id'],7)
                self.assertIn(f'{i}/2',call.kwargs['text'])
            vision.assert_not_called()
            self.assertEqual(bot.read(self.record)['decoded_codes'],[])

    def test_quit(self):
        bot.STOP.set()
        with patch.object(bot,'tell',side_effect=TimeoutError()):
            self.assertFalse(bot.run_scan(1,[self.root/'a',self.root/'b'],self.record))
        self.assertFalse(self.record.exists())

    def test_keyboard(self):
        import sys
        from unittest.mock import Mock
        for key in ['q','Q','\x1b']:
            bot.STOP.clear()
            keyboard=Mock()
            keyboard.getwch.side_effect=[key]
            with patch.dict(sys.modules,msvcrt=keyboard):
                bot.watch_keyboard()
            self.assertTrue(bot.STOP.is_set())

    def test_edits(self):
        bot.write(self.record,{})
        with patch.object(bot,'tell'):
            def send(t): bot.handle({'chat':{'id':1},'text':t},self.root)
            send('/set color Blue\n/set fake invalid')
            self.assertEqual(bot.read(self.record),{})
            send('/set color Blue\n/set product_name Example 22')
            self.assertEqual(bot.read(self.record)['manual_edits'],
                             dict(color='Blue',product_name='Example 22'))
            send('/stop')
            self.assertTrue(bot.STOP.is_set())

    def resolve(self,lines,codes=None,**evidence):
        item=dict(review=[],evidence_by_image=evidence,specifications=[],unclassified_codes=[])
        return resolve(item,{i:[(v,.1) for v in group] for i,group in enumerate(lines,1)},codes or {})

    def test_model(self):
        d=self.resolve([['Model Name:','Widget 22 Pro','AB-3456','SN1234567']],
                       {('Code 128','AB-3456'):[1],('Code 128','SN1234567'):[1]},
                       product_name={'Widget 22':[1],'Widget 22 Pro':[1]})
        self.assertEqual(d['model_number'],'AB-3456')
        self.assertEqual(d['product_name'],'Widget 22 Pro')
        self.assertEqual(d['serial_number'],'SN1234567')

    def test_conflict(self):
        d=self.resolve([['S/N: A1234'],['S/N: B1234']])
        self.assertIsNone(d['serial_number'])
        self.assertIn('B1234',d['review'][0])

    def test_repeated(self):
        d=self.resolve([['Example','Example Book 12'],['Example','Model# AB1234','AB123']],
                       brand={'Example':[1,2],'Retailer':[1]},
                       product_name={'Book 12':[1],'AB123':[2]})
        self.assertEqual(d['brand'],'Example')
        self.assertEqual(d['product_name'],'Book 12')

    def test_long_review(self):
        bot.write(self.record,dict(specifications=['a'*4000],review=['Check the final label']))
        with patch.object(bot,'tell') as send:
            bot.handle({'chat':{'id':1},'text':'/show'},self.root)
            chunks=[call.args[1] for call in send.call_args_list]
            self.assertTrue(all(len(s)<=3800 for s in chunks))
            self.assertIn('Check the final label',''.join(chunks))

    def test_compact(self):
        d={'decoded_codes':[dict(format='QR',value='one\ntwo'),dict(format='EAN',value='003')]}
        self.assertEqual(cloud.compact(d,'decoded_codes'),'QR  one\ntwo  •  EAN  003')
