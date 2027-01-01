import json
import unittest
from unittest.mock import patch
from test_prompt_bangs import j

SEARCH="llm-wiki:wiki_search"
PAGE="llm-wiki:wiki_get_page"
def tool(key, props, required):
    server,name=key.split(":")
    return dict(key=key,server=server,name=name,description="fixture",schema={"type":"object","properties":props,
                "required":required,"additionalProperties":False},trusted=True,proxy=None,client=object())
search=tool(SEARCH,{"q":{"type":"string"},"limit":{"type":"integer","minimum":1,"maximum":100}},["q"])
page=tool(PAGE,{"slug":{"type":"string"},"type":{"type":"string"}},["slug","type"])
def call(key,args):
    return {"role":"assistant","content":"","tool_calls":[{"id":"call1","type":"function","function":{
            "name":key.replace(":", "__"),"arguments":json.dumps(args)}}]}
def response(value):
    return {"content":[{"type":"text","text":json.dumps(value)}]}
def final(text="grounded"):return {"role":"assistant","content":text}
matches=[{"slug":"page-"+str(i),"type":"sources","name":"Page "+str(i),"score":100-i,"snippet":"snippet"} for i in range(20)]
full={"slug":"page-0","type":"sources","body":"Evidence text","path":"sources/page-0.md",
      "frontmatter":{"title":"Title","date":"2026-01-01","source":"raw/source.md"},
      "related_pages":[{"private":"irrelevant"}],"backlinks":[{}]}
class CompactWiki(unittest.TestCase):
    def run_case(self,question,replies,outputs,**overrides):
        cfg=dict(j.DEFAULT,scope="Local",selected=[SEARCH,PAGE],tool_categories={SEARCH:"Local",PAGE:"Local"})
        cfg.update(overrides)
        captured=[]
        def completion(cfg,model,msgs,spec,emit,stop):
            captured.append((dict(cfg),list(msgs),list(spec)))
            return replies.pop(0)
        with patch.object(j,"discover",return_value=([search,page],[])),patch.object(j,"model_id",return_value="fixture"),\
             patch.object(j,"context_capacity",return_value=64000),patch.object(j,"invoke",side_effect=outputs) as invoke,\
             patch.object(j,"completion",side_effect=completion):
            result=j.answer(cfg,[{"role":"user","content":question}],lambda *_:None,j.CancelJob())
        return result,invoke.call_args_list,captured
    def test_search_only_compact_no_auto(self):
        result,calls,steps=self.run_case("How does wake on LAN work?",[call(SEARCH,{"q":"wake on LAN","limit":20}),final()],
                                           [response(matches)])
        self.assertEqual(result,"grounded")
        self.assertEqual(len(calls),1)
        self.assertEqual(calls[0].args[1]["limit"],5)
        evidence=json.loads(steps[1][1][-1]["content"])
        self.assertEqual(len(evidence),5)
        self.assertNotIn("score",evidence[0])
        self.assertEqual(evidence[0]["slug"],"page-0")
    def test_personal_not_forced(self):
        result,calls,steps=self.run_case("What have I learnt from my own experiments?",[final()],[])
        self.assertFalse(steps[0][0]["force_tool"])
        self.assertEqual(len(steps[0][2]),2)
        self.assertEqual(calls,[])
        self.assertEqual(result,"grounded")
    def test_explicit_bang_unchanged(self):
        result,calls,steps=self.run_case("wake on LAN",[call(SEARCH,{"q":"wake on LAN","limit":20}),final()],
                                        [response(matches)],bang_tool=SEARCH)
        self.assertEqual(len(calls),1)
        self.assertEqual(calls[0].args[1]["limit"],20)
        self.assertEqual(len(json.loads(steps[1][1][-1]["content"])),20)
    def test_page_read_only_when_model_requests(self):
        result,calls,steps=self.run_case("wake on LAN",[call(SEARCH,{"q":"wake on LAN"}),call(PAGE,{"type":"sources","slug":"page-0"}),final()],
                                        [response(matches),response(full)])
        self.assertEqual(len(calls),2)
        evidence=json.loads(steps[2][1][-1]["content"])
        self.assertEqual(evidence["body"],"Evidence text")
        self.assertEqual(evidence["frontmatter"]["source"],"raw/source.md")
        self.assertNotIn("related_pages",evidence)
        self.assertNotIn("backlinks",evidence)
    def test_invalid_payload_unchanged(self):
        self.assertEqual(j.wiki.compact_response(SEARCH,"Tool error: unavailable"),"Tool error: unavailable")
    def test_disabled_experiment_preserves_response(self):
        _,calls,steps=self.run_case("wake on LAN",[call(SEARCH,{"q":"wake on LAN","limit":20}),final()],
                                    [response(matches)],wiki_compact=False)
        self.assertEqual(calls[0].args[1]["limit"],20)
        self.assertEqual(len(json.loads(steps[1][1][-1]["content"])),20)
