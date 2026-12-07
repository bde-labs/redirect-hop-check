import json
import unittest
from pathlib import Path

from tests.test_core import hop, run, line


class HeaderTests(unittest.TestCase):
    def chain(self, start='http://a.example/1', end='http://b.example/2', headers=None, body=None, method='POST', following='POST', status=307, args=None):
        return run([hop(url=start, method=method, status=status, location=[end]),
                    hop(url=end, method=following, headers=headers, body=body)], args=args)

    def test_five_line_https_to_http(self):
        self.assertEqual(self.chain('https://a.example/1', 'http://a.example/2', [['Content-Type','v'],['Cookie','v']], {'content_type':'text/plain'}, following='GET', status=303), (1,'hop 2 body-on-retrieval -\nhop 2 body-cross-origin -\nhop 2 downgrade -\nhop 2 content-header content-type\nhop 2 header-forbid cookie\n',''))
    def test_body_cross_origin_only(self): self.assertEqual(self.chain(body={'content_type':'text/plain'}), line('body-cross-origin',2))
    def test_same_origin_307_body_silent(self): self.assertEqual(self.chain(end='http://a.example/2', body={'content_type':'text/plain'}), (0,'',''))
    def test_host_then_content_header(self): self.assertEqual(self.chain(end='http://a.example/2',headers=[['Host','b.example'],['Content-Type','v']],following='GET',status=303), (1,'hop 2 host-mismatch host\nhop 2 content-header content-type\n',''))
    def test_host_space_mismatch(self): self.assertEqual(self.chain(end='http://a.example/2',headers=[['Host',' a.example ']]), line('host-mismatch',2,'host'))
    def test_host_port_080_mismatch(self): self.assertEqual(self.chain(end='http://a.example/2',headers=[['Host','a.example:080']]), line('host-mismatch',2,'host'))
    def test_host_default_port_match(self): self.assertEqual(self.chain(end='http://a.example/2',headers=[['Host','a.example:80']]), (0,'',''))
    def test_host_case_match(self): self.assertEqual(self.chain(end='http://a.example/2',headers=[['Host','A.Example']]), (0,'',''))
    def test_ipv6_host_brackets(self):
        for value, expected in [('[::1]',(0,'','')),('::1',line('host-mismatch',2,'host'))]:
            with self.subTest(value=value): self.assertEqual(self.chain('http://[::1]/1','http://[::1]/2', [['Host',value]]), expected)
    def test_upgrade_is_not_downgrade(self): self.assertEqual(self.chain(end='https://a.example/2'), (0,'',''))
    def test_subdomain_is_different_origin(self): self.assertEqual(self.chain(end='http://sub.a.example/2',body={'content_type':'text/plain'}), line('body-cross-origin',2))
    def test_header_order_sensitive_then_forbid(self):
        result=self.chain(headers=[['X-API-Key','v'],['Authorization','v']],args=['--json','a.json'])
        self.assertEqual(result,(1,'{"findings":[{"hop":2,"code":"header-sensitive","detail":"x-api-key","header_index":1},{"hop":2,"code":"header-forbid","detail":"authorization","header_index":2}],"notes":[]}\n',''))
    def test_content_type_is_not_also_sensitive(self): self.assertEqual(self.chain(headers=[['Content-Type','v']],following='GET',status=303,args=['--sensitive-header','Content-Type','a.json']), line('content-header',2,'content-type'))
    def test_sensitive_caret(self): self.assertEqual(self.chain(headers=[['X^Name','v']],args=['--sensitive-header','X^Name','a.json']), line('header-sensitive',2,'x^name'))
    def test_sensitive_pipe(self): self.assertEqual(self.chain(headers=[['X|Name','v']],args=['--sensitive-header','X|Name','a.json']), line('header-sensitive',2,'x|name'))
    def test_duplicate_header_once_each(self): self.assertEqual(self.chain(headers=[['Cookie','v'],['cookie','v']]), (1,'hop 2 header-forbid cookie\nhop 2 header-forbid cookie\n',''))
    def test_same_origin_sensitive_silent(self): self.assertEqual(self.chain(end='http://a.example/2',headers=[['Host','a.example'],['Content-Type','v'],['X-API-Key','v']],args=['--sensitive-header','Host','--sensitive-header','Content-Type','a.json']), (0,'',''))
    def test_cross_origin_host_is_forbid(self): self.assertEqual(self.chain(headers=[['Host','b.example']]), line('header-forbid',2,'host'))
    def test_referrer_is_not_referer(self): self.assertEqual(self.chain(headers=[['Referrer','v'],['Referer','v']]), line('header-forbid',2,'referer'))
    def test_default_port_same_origin(self): self.assertEqual(self.chain('http://a.example:80/1','http://a.example/2',body={'content_type':'text/plain'}), (0,'',''))
    def test_loop_stdout_unchanged(self): self.assertEqual(run([hop(url='http://a.example/1',status=302,location=['/1']),hop(url='http://a.example/1')]),line('loop',2,'http://a.example/1'))
    def test_hop_limit_stdout_unchanged(self): self.assertEqual(run([hop(url='http://a.example/1',status=302,location=['/2']),hop(url='http://a.example/2',status=302,location=['/3'])],args=['--limit','1','a.json']),line('hop-limit',2,'1'))
    def test_marker_absent_finished(self):
        result=self.chain(headers=[['X-Name','MARKERVALUE'],['Cookie','v']])
        self.assertEqual(result,line('header-forbid',2,'cookie'))
    def test_downgrade_sample_bytes(self):
        raw=Path('samples/fail-downgrade.json').read_bytes()
        self.assertEqual(run(raw=raw),(1,'hop 2 body-on-retrieval -\nhop 2 body-cross-origin -\nhop 2 downgrade -\nhop 2 content-header content-type\nhop 2 header-forbid cookie\n',''))
