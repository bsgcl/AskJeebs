import unittest
from unittest.mock import patch

from test_prompt_bangs import j

EXA_SEARCH = "Exa Basic:web_search_exa"
OTHER = "desktop-commander:list_directory"


def tool(key, name):
    return {"key":key,"server":key.split(":",1)[0],"name":name,"description":"fixture",
            "schema":{"type":"object","properties":{},"additionalProperties":False},
            "proxy":None,"client":object(),"trusted":True}


class RiffScopeTests(unittest.TestCase):
    def run_riff(self, raw, replies, previous=None):
        command=j.re.match(r"^!!([A-Za-z][A-Za-z0-9_-]*)(?:\s+|$)",raw)
        self.assertIsNotNone(command)
        self.assertEqual(command[1].casefold(),"riff")
        prompt=j.riff_handler(raw[command.end():])
        # Mirrors App.ask: canonical prompt is prepended, and prior turns are present
        # in UI history but answer_impl must isolate riff to its newest request.
        canonical=j.parse_named_bang("!!riff "+prompt)
        history=(previous or [])+[{"role":"user","content":canonical}]
        cfg=dict(j.DEFAULT,scope="Web",riff_bang=True,named_bang=True,
                 original_request=raw,selected=[EXA_SEARCH,OTHER],tool_categories={EXA_SEARCH:"Web",OTHER:"Local"})
        search=tool(EXA_SEARCH,"web_search_exa")
        unrelated=tool(OTHER,"list_directory")
        response={"content":[{"type":"text","text":"Search result https://example.org/film"}]}
        with patch.object(j,"discover",return_value=([search,unrelated],[])), \
             patch.object(j,"model_id",return_value="fixture"), \
             patch.object(j,"context_capacity",return_value=4096), \
             patch.object(j,"invoke",return_value=response) as invoke, \
             patch.object(j,"completion",side_effect=replies) as complete:
            events=[]
            result=j.answer(cfg,history,lambda *args:events.append(args),j.CancelJob())
            self.assertEqual(events[-1],("context",(previous or [])+[{"role":"user","content":raw},{"role":"assistant","content":result}]))
        return result,complete,invoke,canonical

    def test_actual_riff_dispatch_avoids_unbound_t_and_isolates_history(self):
        calls={"role":"assistant","content":"","tool_calls":[{"id":"s1","type":"function","function":{"name":"Exa_Basic__web_search_exa","arguments":"{}"}}]}
        final={"role":"assistant","content":"{\"status\":\"reply\",\"dialogue\":\"Verified response\",\"character\":\"Speaker\"}"}
        previous=[{"role":"user","content":"older unrelated turn"},{"role":"assistant","content":"old response"}]
        result,complete,invoke,canonical=self.run_riff("!!riff Don't do that. Don't give me hope",[calls,final],previous)
        self.assertIn("very next line",canonical)
        self.assertEqual(result,"Verified response\n- Speaker\n- Search sources: [Source 1](https://example.org/film)")
        invoke.assert_called_once()
        self.assertEqual(invoke.call_args.args[0]["key"],EXA_SEARCH)
        self.assertEqual(len(complete.call_args_list),2)
        self.assertTrue(all(call.args[3] and {row["function"]["name"] for row in call.args[3]}=={"Exa_Basic__web_search_exa"}
                            for call in complete.call_args_list))
        first_messages=complete.call_args_list[0].args[2]
        self.assertIn(canonical,[message["content"] for message in first_messages if message["role"]=="user"])
        self.assertEqual(sum(message["role"]=="user" for message in first_messages),1) # current request only

    def test_uppercase_riff_and_model_cannot_call_other_mcp(self):
        malicious={"role":"assistant","content":"","tool_calls":[{"id":"x1","type":"function","function":{"name":"desktop_commander__list_directory","arguments":"{}"}}]}
        # The model requests an undisclosed tool; only the Exa schema is offered and the
        # application must not invoke the unrelated discovered tool.
        result,complete,invoke,_=self.run_riff("!!RIFF Are you not entertained?",[malicious,malicious])
        invoke.assert_not_called()
        self.assertIn("couldn't verify",result)
        for call in complete.call_args_list:
            self.assertTrue(all(row["function"]["name"]=="Exa_Basic__web_search_exa" for row in call.args[3]))

    def test_unverified_response_demurs(self):
        search_call={"role":"assistant","content":"","tool_calls":[{"id":"s1","type":"function","function":{"name":"Exa_Basic__web_search_exa","arguments":"{}"}}]}
        final={"role":"assistant","content":"{\"status\":\"unverified\"}"}
        result,_,_,_=self.run_riff("!!riff invented purple toaster dialogue",[search_call,final])
        self.assertEqual(result,"I couldn't verify the reference from Exa search results.\n\n- Search sources: [Source 1](https://example.org/film)")

    def test_empty_riff_is_rejected(self):
        with self.assertRaisesRegex(ValueError,"Enter dialogue or a reference"):
            j.riff_handler("  ")


if __name__ == "__main__":
    unittest.main()
