"""Generic hook regressions: no live model/MCP and no tool-specific client logic."""
import json
import unittest
from unittest.mock import patch
from test_prompt_bangs import j
from raw_requests import raw_arguments,validate_arguments,ArgumentError

SCHEMA={'type':'object','properties':{'query':{'type':'string'},'date':{'type':'string'}},'additionalProperties':False}
class RawRequests(unittest.TestCase):
    def setUp(self):
        self.key='public:search'
        self.cfg=dict(j.DEFAULT,selected=[self.key],tool_categories={self.key:'Web'},scope='Specific',specific_tools=[self.key],bang_tool=self.key,raw_request_tools={self.key:'query'})
        self.tool={'key':self.key,'server':'public','name':'search','schema':SCHEMA,'trusted':True,'description':'Read fixture'}
        self.result={'content':[{'type':'text','text':json.dumps({'display_verbatim':True,'display_title':'Fixture','display_markdown':'Exact source https://example.org'})}]}
    def run_hook(self,q,approve=lambda *a:True):
        with patch.object(j,'discover',return_value=([self.tool],[])),patch.object(j,'invoke',return_value=self.result) as invoke,patch.object(j,'completion',side_effect=AssertionError('model must not run')),patch.object(j,'model_id',side_effect=AssertionError('model discovery must not run')):
            answer=j.answer(self.cfg,[{'role':'user','content':q}],lambda *a:None,j.CancelJob(),approve)
            return answer,invoke.call_args_list
    def test_raw_exact_text_direct_and_no_history(self):
        q='Avengers Doomsday at Belmont tomorrow\nplease'
        answer,calls=self.run_hook(q)
        self.assertEqual(calls[0].args[1],{'query':q});self.assertIn('Exact source https://example.org',answer)
    def test_direct_result_retains_original_selector_and_prior_context(self):
        previous=[{"role":"user","content":"older question"},{"role":"assistant","content":"older answer"}]
        cfg=dict(self.cfg,original_request="!!3 movie")
        events=[]
        with patch.object(j,"discover",return_value=([self.tool],[])),patch.object(j,"invoke",return_value=self.result) as invoke,patch.object(j,"completion",side_effect=AssertionError("model must not run")):
            result=j.answer(cfg,previous+[{"role":"user","content":"movie"}],lambda *a:events.append(a),j.CancelJob())
            self.assertEqual(invoke.call_args.args[1],{"query":"movie"})
            self.assertEqual(events[-1],("context",previous+[{"role":"user","content":"!!3 movie"},{"role":"assistant","content":result}]))
    def test_explicit_json_preserved(self):
        _,calls=self.run_hook('{"date":"2027-01-01","query":"I Play Rocky at Belmont"}')
        self.assertEqual(calls[0].args[1],{'date':'2027-01-01','query':'I Play Rocky at Belmont'})
    def test_schema_rejection_no_dispatch(self):
        for q in ['{"query":3}','{"query":"x","other":1}','{bad']:
            with self.subTest(q=q),self.assertRaises(ValueError):self.run_hook(q)
        self.cfg['raw_request_tools'][self.key]='undeclared'
        with self.assertRaises(ValueError):self.run_hook('question')
    def test_approval_denial_preserved(self):
        self.tool['trusted']=False
        answer,calls=self.run_hook('question',lambda *a:False)
        self.assertFalse(calls);self.assertEqual(answer,'Tool not approved.')
    def test_optin_not_global_and_unrelated_existing_pipeline(self):
        for mapping in [{},{'other:read':'query'}]:
            self.cfg['raw_request_tools']=mapping
            message={'role':'assistant','content':'','tool_calls':[{'id':'1','function':{'name':'public__search','arguments':'{"query":"model-generated"}'}}]}
            with patch.object(j,'discover',return_value=([self.tool],[])),patch.object(j,'invoke',return_value=self.result) as invoke,patch.object(j,'model_id',return_value='fixture'),patch.object(j,'context_capacity',return_value=8192),patch.object(j,'completion',side_effect=[message,{'content':'done'}]) as completion:
                j.answer(self.cfg,[{'role':'user','content':'original'}],lambda *a:None,j.CancelJob())
                self.assertTrue(completion.called);self.assertEqual(invoke.call_args.args[1],{'query':'model-generated'})
    def test_no_selector_keeps_existing_path(self):
        self.cfg.pop('bang_tool')
        with patch.object(j,'discover',return_value=([self.tool],[])),patch.object(j,'model_id',return_value='fixture'),patch.object(j,'context_capacity',return_value=8192),patch.object(j,'completion',return_value={'content':'ordinary'}) as complete,patch.object(j,'invoke') as invoke:
            self.assertEqual(j.answer(self.cfg,[{'role':'user','content':'question'}],lambda *a:None,j.CancelJob()),'ordinary')
            self.assertTrue(complete.called);invoke.assert_not_called()
    def test_mapping_validation_and_required_fields(self):
        self.assertIsNone(raw_arguments({},self.key,'q',SCHEMA))
        self.assertIsNone(raw_arguments(None,self.key,'q',SCHEMA))
        s={**SCHEMA,'required':['date']}
        with self.assertRaises(ArgumentError):validate_arguments(raw_arguments({self.key:'query'},self.key,'q',s),s)
        with self.assertRaises(ArgumentError):raw_arguments({self.key:'date'},self.key,'q',{'properties':{'date':{'type':'integer'}}})

if __name__=='__main__':unittest.main()
