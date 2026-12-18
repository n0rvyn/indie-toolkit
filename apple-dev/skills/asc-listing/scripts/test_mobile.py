import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import asc_manage as m
import asc_assets as mobile
from test_asc_manage import Fake, before, manifest


class Locales(unittest.TestCase):
    def exercise(self, value):
        class Auto(Fake):
            def request(self, method, path, body):
                if path == '/v1/appStoreVersionLocalizations':
                    raise ValueError('duplicate version POST')
                super().request(method, path, body)
                if path == '/v1/appInfoLocalizations':
                    self.state['locales']['zh-Hans']['version'] = {
                        'id':'auto', 'attributes':{'locale':'zh-Hans','description':value}}
        api = Auto()
        with tempfile.TemporaryDirectory() as tmp, patch.object(
                m,'snapshot',side_effect=lambda api,scope:copy.deepcopy(api.state)):
            receipt=m.apply(api,m.prepare(manifest(),before(),Path('.')),Path(tmp)/'receipt')
        self.assertTrue(receipt['complete'])
        return [p for method,p,_ in api.calls if p.endswith('/auto')]

    def test_patch_generated_half(self):
        self.assertEqual(len(self.exercise(None)),1)

    def test_skip_matching_half(self):
        self.assertEqual(self.exercise('说明'),[])

    def test_keep_concurrent_input(self):
        with self.assertRaisesRegex(ValueError,'conflict'):
            self.exercise('owner edit')



class Assets(unittest.TestCase):
    def setUp(self):
        self.scope = dict(before()['scope'], platform='IOS', locales=['en-US'])
        self.doc = dict(scope=self.scope, assets=[
            dict(locale='en-US',slot=s,paths=[s+'.png'],approved=True) for s in mobile.SLOTS])
        self.saved = {s:[] for s in mobile.SLOTS}
        self.uploaded = {}
        self.ops = []
        self.fake = unittest.mock.Mock()
        self.fake.request.side_effect = self.request

    def request(self, method, path, body=None):
        if method == 'GET' and path.endswith('/assetLibrary'):
            return {'data':{'id':'library'}}
        self.assertEqual((method,path), ('POST','/v1/appAssetLibraryPlacements'))
        row = body['data']
        rel = row['relationships']
        self.assertEqual(rel['appStoreVersionLocalization']['data']['id'],'vl')
        img = rel['image']['data']['id']
        im, cat = self.uploaded[img]
        slot = img.split('.')[0]
        self.assertEqual(row['attributes'],dict(zip(['placementType','placementGroup'],mobile.SLOTS[slot])))
        self.saved[slot].append(dict(id=img,image_id=img,state='ACTIVE',image=dict(
            fileName=img,referenceName=m.image_reference(im),fileSize=22,category=cat,
            state='COMPLETE',specId=slot)))
        return {'data':{'id':img}}

    def upload(self,api,library,im,record,*,category):
        key = im['file_name']
        self.assertEqual(category,'CREATIVE_ASSETS' if key in ('header.png','search.png') else m.IMAGE_CATEGORY)
        self.uploaded[key]=(im,category)
        return key

    def exercise(self,mode,**kwargs):
        with patch.object(m,'snapshot',return_value=before()), patch.object(
                mobile,'rules',side_effect=lambda _,s:('CREATIVE_ASSETS' if s in ('header','search') else m.IMAGE_CATEGORY,1,[s])), patch.object(
                mobile,'inspect',side_effect=lambda p,s:dict(file_name=p.name,sha256=p.name,size=22,dimensions=[1398,2034],allowed=s)), patch.object(
                mobile,'read_slot',side_effect=lambda a,l,s:copy.deepcopy(self.saved[s])), patch.object(
                m,'upload_image',side_effect=self.upload),patch.object(m,'wait_for_images'):
            mobile.process(self.fake,self.doc,Path('.'),mode,self.ops.append,**kwargs)

    def test_check_then_apply_then_readback_then_resume(self):
        self.exercise('check')
        self.assertEqual(self.fake.request.call_count,0)
        self.exercise('apply')
        self.assertEqual(len(self.uploaded),6)
        count=self.fake.request.call_count
        self.exercise('readback')
        self.exercise('apply')
        self.assertEqual(self.fake.request.call_count,count)

    def test_resume_partial_slot_only_uploads_remaining_images(self):
        self.doc['assets'] = self.doc['assets'][:1]
        self.exercise('apply')
        self.doc['assets'][0]['paths'].append('iphone.2.png')
        with patch.object(mobile,'rules',return_value=(m.IMAGE_CATEGORY,10,['iphone'])), patch.object(
                m,'snapshot',return_value=before()), patch.object(mobile,'inspect',side_effect=lambda p,s:dict(
                file_name=p.name,sha256=p.name,size=22,dimensions=[1398,2034],allowed=s)), patch.object(
                mobile,'read_slot',side_effect=lambda a,l,s:copy.deepcopy(self.saved[s])), patch.object(
                m,'upload_image',side_effect=self.upload) as uploads, patch.object(m,'wait_for_images'):
            mobile.process(self.fake,self.doc,Path('.'),'apply',self.ops.append)
            self.assertEqual(uploads.call_count,1)
            self.assertEqual([x['image_id'] for x in self.saved['iphone']],['iphone.png','iphone.2.png'])

    def test_incomplete_and_pending_are_not_success(self):
        with self.assertRaisesRegex(ValueError,'incomplete'):
            self.exercise('readback')
        self.exercise('apply')
        self.saved['header'][0]['state']='ASSET_PROCESSING'
        with self.assertRaisesRegex(ValueError,'pending'):
            self.exercise('readback')

    def test_no_overwrite_or_out_of_scope_writes(self):
        self.doc['assets'][-1]['locale']='fr-FR'
        with self.assertRaises(ValueError):
            self.exercise('apply')
        self.assertFalse(self.uploaded)
        self.doc['assets'][-1]['locale']='en-US'
        self.exercise('apply')
        self.saved['search'][0]['image']['referenceName']='owner'
        count=self.fake.request.call_count
        with self.assertRaises(ValueError):
            self.exercise('apply')
        self.assertEqual(self.fake.request.call_count,count)

    def test_search_ratio_and_alpha(self):
        spec=dict(specId='search',dimensions=dict(minWidth=1920,maxWidth=3840,minHeight=1280,maxHeight=2560),
                  aspectRatio='3:2',mimeTypes=['image/png'],fileExtensions=['.png'],maxFileSize=100)
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'art.png'
            p.write_bytes(b'fixture')
            for h,alpha in [(1280,True),(1400,False),(1280,False)]:
                with patch.object(m,'probe_image',return_value=dict(format='PNG',width=1920,height=h,has_alpha=alpha)):
                    if alpha or h!=1280:
                        with self.assertRaises(ValueError):mobile.inspect(p,[spec])
                    else:self.assertEqual(mobile.inspect(p,[spec])['allowed'],['search'])

    def test_refdata_separates_default_profile_types(self):
        data=dict(imageSpecs=[],placementTypes=[],features=[dict(featureId='APP_STORE_VERSIONS',placementPolicies=[])])
        for slot in ['header','search']:
            kind,group=mobile.SLOTS[slot]
            data['imageSpecs'].append(dict(specId=slot))
            data['placementTypes'].append(dict(placementTypeId=kind,acceptsAssetCategories=['CREATIVE_ASSETS'],
                                              specMappings=[dict(placementGroupId=group,specs=[slot,'video'])]))
            data['features'][0]['placementPolicies'].append(dict(placementType=kind,groupLimits=[dict(groupIds=[group],maxCount=1)]))
        for slot in ['header','search']:
            self.assertEqual(mobile.rules([dict(attributes=data)],slot),('CREATIVE_ASSETS',1,[dict(specId=slot)]))

    def test_full_listing_fails_before_upload_when_medium_missing(self):
        self.doc['assets'] = [a for a in self.doc['assets'] if a['slot'] != 'iphone-medium']
        with self.assertRaisesRegex(ValueError, 'en-US/iphone-medium'):
            self.exercise('apply', full_listing='both')
        self.assertFalse(self.uploaded)
        self.assertFalse(self.fake.request.called)

    def test_duo_panels_and_locales_are_independent(self):
        jobs = {('en-US',s):('vl','cat',[],[]) for s in mobile.SLOTS}
        shots = jobs['en-US','duo'][2]
        shots.append(dict(dimensions=[1398,2034]))
        with self.assertRaisesRegex(ValueError, 'duo/inner'):
            mobile.require_coverage(['en-US'], jobs, 'both')
        shots.append(dict(dimensions=[2007,2853]))
        mobile.require_coverage(['en-US'], jobs, 'both')
        with self.assertRaisesRegex(ValueError, 'zh-Hans/header.*zh-Hans/search'):
            mobile.require_coverage(['en-US','zh-Hans'], jobs, 'both')
        shots.pop(0)
        with self.assertRaisesRegex(ValueError, 'duo/outer'):
            mobile.require_coverage(['en-US'], jobs, 'iphone')
        del jobs['en-US','duo']
        mobile.require_coverage(['en-US'], jobs, 'ipad')
